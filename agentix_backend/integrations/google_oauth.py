"""User-bound Google OAuth grants. Provider errors never expose credentials."""
import base64
import hashlib
import json
import secrets
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

import httpx
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from companies.models import CompanyUser
from .google_models import GoogleGrant, GoogleOAuthAttempt


GMAIL_READ = 'https://www.googleapis.com/auth/gmail.readonly'
GMAIL_SEND = 'https://www.googleapis.com/auth/gmail.send'
AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
REVOKE_URL = 'https://oauth2.googleapis.com/revoke'


class GoogleError(Exception):
    def __init__(self, code, status=502):
        super().__init__(code)
        self.code = code
        self.status = status


def configured():
    return all((settings.GOOGLE_OAUTH_CLIENT_ID, settings.GOOGLE_OAUTH_CLIENT_SECRET,
                settings.GOOGLE_OAUTH_REDIRECT_URI, settings.GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY))


def _cipher():
    if not configured():
        raise GoogleError('google_oauth_not_configured', 503)
    try:
        redirect = urlsplit(settings.GOOGLE_OAUTH_REDIRECT_URI)
        if (not redirect.hostname or redirect.username or redirect.password or redirect.query or redirect.fragment
                or not (redirect.scheme == 'https'
                        or redirect.scheme == 'http' and redirect.hostname in {'localhost', '127.0.0.1', '::1'})):
            raise ValueError('Invalid OAuth redirect URI')
        return Fernet(settings.GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY.encode())
    except ValueError:
        raise GoogleError('google_oauth_not_configured', 503) from None


def _member(user_id, company_id):
    return CompanyUser.objects.filter(user_id=user_id, user__is_active=True,
                                      company_id=company_id).exists()


def _digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def _verifier(state):
    return salted_hmac('agentix.google.pkce', state, algorithm='sha256').hexdigest()


def _challenge(state):
    digest = hashlib.sha256(_verifier(state).encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b'=').decode()


def _tokens(grant):
    try:
        return json.loads(_cipher().decrypt(bytes(grant.encrypted_tokens)))
    except (InvalidToken, ValueError):
        raise GoogleError('google_grant_unreadable', 503) from None


def _store(data):
    return _cipher().encrypt(json.dumps(data).encode())


def begin(user_id, company_id, scope):
    _cipher()
    if scope not in {GMAIL_READ, GMAIL_SEND} or not _member(user_id, company_id):
        raise GoogleError('google_scope_denied', 404)
    state = secrets.token_urlsafe(32)
    now = timezone.now()
    GoogleOAuthAttempt.objects.filter(expires_at__lte=now).delete()
    GoogleOAuthAttempt.objects.create(user_id=user_id, company_id=company_id,
                                      state_digest=_digest(state), requested_scope=scope,
                                      expires_at=now + timedelta(minutes=10))
    return AUTH_URL + '?' + urlencode({
        'client_id': settings.GOOGLE_OAUTH_CLIENT_ID, 'redirect_uri': settings.GOOGLE_OAUTH_REDIRECT_URI,
        'response_type': 'code', 'scope': f'openid email {scope}', 'access_type': 'offline',
        'include_granted_scopes': 'true', 'prompt': 'consent select_account', 'state': state,
        'code_challenge': _challenge(state), 'code_challenge_method': 'S256',
    }), state


def _exchange(fields):
    try:
        response = httpx.post(TOKEN_URL, data={
            **fields, 'client_id': settings.GOOGLE_OAUTH_CLIENT_ID,
            'client_secret': settings.GOOGLE_OAUTH_CLIENT_SECRET,
        }, timeout=10)
        data = response.json()
    except (httpx.HTTPError, ValueError):
        raise GoogleError('google_token_unavailable') from None
    if not isinstance(data, dict):
        raise GoogleError('google_token_unavailable')
    if data.get('error') == 'invalid_grant':
        raise GoogleError('google_reconnect_required', 409)
    if response.status_code != 200 or not isinstance(data.get('access_token'), str):
        raise GoogleError('google_token_unavailable')
    return data


def _updated(response, previous=None):
    previous = previous or {}
    refresh = response.get('refresh_token', previous.get('refresh_token'))
    try:
        expires = int(response['expires_in'])
        scopes = response.get('scope', ' '.join(previous.get('scopes', []))).split()
    except (KeyError, TypeError, ValueError, AttributeError):
        raise GoogleError('google_token_unavailable') from None
    if not refresh or not scopes or expires <= 0:
        raise GoogleError('google_reconnect_required', 409)
    return dict(access_token=response['access_token'], refresh_token=refresh, scopes=scopes,
                expires_at=timezone.now().timestamp() + expires, email=previous.get('email'))


def _account(access):
    try:
        response = httpx.get('https://openidconnect.googleapis.com/v1/userinfo',
                             headers={'Authorization': f'Bearer {access}'}, timeout=10)
        response.raise_for_status()
        identity = response.json()
    except (httpx.HTTPError, ValueError):
        raise GoogleError('google_identity_unavailable') from None
    if (not isinstance(identity, dict) or identity.get('email_verified') is not True
            or not isinstance(identity.get('email'), str)):
        raise GoogleError('google_identity_unavailable')
    try:
        validate_email(identity['email'])
    except ValidationError:
        raise GoogleError('google_identity_unavailable') from None
    return identity['email']


def complete(state, cookie, code):
    if (not state or len(state) > 100 or not state.isascii() or not cookie
            or not cookie.isascii() or not secrets.compare_digest(state, cookie)):
        raise GoogleError('google_invalid_state', 400)
    failure = None
    with transaction.atomic():
        attempt = GoogleOAuthAttempt.objects.select_for_update().filter(
            state_digest=_digest(state), expires_at__gt=timezone.now(),
        ).first()
        if attempt is None:
            raise GoogleError('google_invalid_state', 400)
        attempt.delete()
        try:
            if not code or not _member(attempt.user_id, attempt.company_id):
                raise GoogleError('google_consent_failed', 400)
            tokens = _updated(_exchange({
                'grant_type': 'authorization_code', 'code': code, 'code_verifier': _verifier(state),
                'redirect_uri': settings.GOOGLE_OAUTH_REDIRECT_URI,
            }))
            tokens['email'] = _account(tokens['access_token'])
            if attempt.requested_scope not in tokens['scopes']:
                raise GoogleError('google_scope_denied', 403)
            if not _member(attempt.user_id, attempt.company_id):
                raise GoogleError('google_scope_denied', 404)
            GoogleGrant.objects.update_or_create(user_id=attempt.user_id, company_id=attempt.company_id,
                                                 defaults={'encrypted_tokens': _store(tokens)})
        except GoogleError as exc:
            failure = exc
    if failure:
        raise failure


def grant_status(user_id, company_id):
    if not _member(user_id, company_id):
        raise GoogleError('google_scope_denied', 404)
    grant = GoogleGrant.objects.filter(user_id=user_id, company_id=company_id).first()
    tokens = _tokens(grant) if grant else {}
    return {'connected': bool(grant), 'scopes': tokens.get('scopes', []), 'email': tokens.get('email')}


def _credentials(user_id, company_id, scope):
    if not _member(user_id, company_id):
        raise GoogleError('google_scope_denied', 404)
    revoked = False
    with transaction.atomic():
        grant = GoogleGrant.objects.select_for_update().filter(
            user_id=user_id, company_id=company_id,
        ).first()
        if grant is None:
            raise GoogleError('google_connect_required', 409)
        tokens = _tokens(grant)
        if scope not in tokens['scopes']:
            raise GoogleError('google_scope_required', 403)
        if tokens['expires_at'] <= timezone.now().timestamp() + 60:
            try:
                tokens = _updated(_exchange({'grant_type': 'refresh_token',
                                              'refresh_token': tokens['refresh_token']}), tokens)
            except GoogleError as exc:
                if exc.code != 'google_reconnect_required':
                    raise
                grant.delete()
                revoked = True
            else:
                grant.encrypted_tokens = _store(tokens)
                grant.save(update_fields=['encrypted_tokens'])
    if revoked:
        raise GoogleError('google_reconnect_required', 409)
    if scope not in tokens['scopes']:
        raise GoogleError('google_scope_required', 403)
    return tokens


def access_token(user_id, company_id, scope):
    return _credentials(user_id, company_id, scope)['access_token']


def send_credentials(user_id, company_id):
    tokens = _credentials(user_id, company_id, GMAIL_SEND)
    if not tokens['email']:
        raise GoogleError('google_reconnect_required', 409)
    return tokens['access_token'], tokens['email']


def disconnect(user_id, company_id):
    if not _member(user_id, company_id):
        raise GoogleError('google_scope_denied', 404)
    with transaction.atomic():
        GoogleOAuthAttempt.objects.filter(user_id=user_id, company_id=company_id).delete()
        grant = GoogleGrant.objects.select_for_update().filter(
            user_id=user_id, company_id=company_id,
        ).first()
        if grant is None:
            return {'connected': False, 'revoked': False}
        token = _tokens(grant)['refresh_token']
        grant.delete()
    try:
        response = httpx.post(REVOKE_URL, data={'token': token}, timeout=10)
    except httpx.HTTPError:
        return {'connected': False, 'revoked': False}
    return {'connected': False, 'revoked': response.status_code == 200}
