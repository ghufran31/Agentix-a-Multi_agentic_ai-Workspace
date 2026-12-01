from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.core import signing
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from rest_framework import permissions, serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import google_oauth as oauth
from .provider_catalog import catalog


COOKIE = 'agentix_google_oauth_state'
HANDOFF_SALT = 'agentix.google.browser-handoff.v1'


def _cookie_path():
    return urlsplit(settings.GOOGLE_OAUTH_REDIRECT_URI).path or '/'


def _callback_redirect(response, status, code=None):
    target = getattr(settings, 'AGENTIX_FRONTEND_INTEGRATIONS_URL', '').strip()
    if not target:
        return response
    parsed = urlsplit(target)
    if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
        return response
    params = {'oauth': status}
    if code:
        params['oauth_error'] = code
    separator = '&' if parsed.query else '?'
    redirect = HttpResponseRedirect(f'{target}{separator}{urlencode(params)}')
    redirect.delete_cookie(COOKIE, path=_cookie_path(), samesite='Lax')
    redirect['Referrer-Policy'] = 'no-referrer'
    return redirect


def _error(exc):
    return Response({'code': exc.code}, status=exc.status)


class CompanyInput(serializers.Serializer):
    company_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)


class AuthorizeInput(CompanyInput):
    access = serializers.ChoiceField(choices=['read', 'send'], default='read')
    browser_handoff = serializers.BooleanField(default=False)


def _frontend_origin():
    target = urlsplit(settings.AGENTIX_FRONTEND_INTEGRATIONS_URL)
    if target.scheme in {'https', 'http'} and target.netloc and not (target.username or target.password):
        return f'{target.scheme}://{target.netloc}'
    return None


def _state_cookie(response, state):
    response.set_cookie(COOKIE, state, max_age=600, httponly=True,
                        secure=urlsplit(settings.GOOGLE_OAUTH_REDIRECT_URI).scheme == 'https',
                        samesite='Lax', path=_cookie_path())
    return response


def _begin_authorization(request, reconnect=False):
    inputs = AuthorizeInput(data=request.data)
    inputs.is_valid(raise_exception=True)
    browser_handoff = inputs.validated_data['browser_handoff']
    origin = request.headers.get('Origin')
    if browser_handoff and (not origin or origin != _frontend_origin()):
        return _error(oauth.GoogleError('google_origin_denied', 403))
    scope = {'read': oauth.GMAIL_READ, 'send': oauth.GMAIL_SEND}[inputs.validated_data['access']]
    try:
        url, browser_state = oauth.begin(request.user.pk, inputs.validated_data['company_id'], scope)
    except oauth.GoogleError as exc:
        return _error(exc)
    if browser_handoff:
        callback = urlsplit(settings.GOOGLE_OAUTH_REDIRECT_URI)
        data = {
            'handoff_url': f'{callback.scheme}://{callback.netloc}{reverse("google-handoff")}',
            'handoff_token': signing.dumps([browser_state, origin], salt=HANDOFF_SALT),
        }
    else:
        data = {'authorization_url': url}
    if reconnect:
        data['reconnect'] = True
    return Response(data) if browser_handoff else _state_cookie(Response(data), browser_state)


@never_cache
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def authorize(request):
    return _begin_authorization(request)


@never_cache
@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def handoff(request):
    # A top-level POST lets the API set a first-party Lax cookie before Google.
    origin = request.headers.get('Origin')
    if not origin or origin != _frontend_origin():
        return _error(oauth.GoogleError('google_origin_denied', 403))
    token = request.data.get('ticket')
    if not isinstance(token, str) or len(token) > 512:
        return _error(oauth.GoogleError('google_invalid_state', 400))
    try:
        state, signed_origin = signing.loads(token, salt=HANDOFF_SALT, max_age=60)
        if signed_origin != origin:
            raise signing.BadSignature
    except signing.BadSignature:
        return _error(oauth.GoogleError('google_invalid_state', 400))
    try:
        url, browser_state = oauth.handoff(state)
    except oauth.GoogleError as exc:
        return _error(exc)
    response = HttpResponseRedirect(url, status=303)
    response['Referrer-Policy'] = 'no-referrer'
    return _state_cookie(response, browser_state)


@never_cache
@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def callback(request):
    failure_code = None
    try:
        oauth.complete(request.query_params.get('state'), request.COOKIES.get(COOKIE),
                       request.query_params.get('code'))
    except oauth.GoogleError as exc:
        response = _error(exc)
        failure_code = exc.code
    else:
        response = Response({'connected': True})
    response.delete_cookie(COOKIE, path=_cookie_path(), samesite='Lax')
    response['Referrer-Policy'] = 'no-referrer'
    if 'text/html' in request.headers.get('Accept', ''):
        status = 'success' if not response.exception else 'error'
        return _callback_redirect(response, status, failure_code)
    return response


@never_cache
@api_view(['GET', 'DELETE'])
@permission_classes([permissions.IsAuthenticated])
def connection(request):
    inputs = CompanyInput(data=request.query_params)
    inputs.is_valid(raise_exception=True)
    operation = oauth.grant_status if request.method == 'GET' else oauth.disconnect
    try:
        return Response(operation(request.user.pk, inputs.validated_data['company_id']))
    except oauth.GoogleError as exc:
        return _error(exc)


@never_cache
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def health(request):
    inputs = CompanyInput(data=request.query_params)
    inputs.is_valid(raise_exception=True)
    try:
        result = oauth.grant_status(request.user.pk, inputs.validated_data['company_id'])
    except oauth.GoogleError as exc:
        return _error(exc)
    result['configuration_available'] = oauth.configuration_status()
    result['provider'] = 'google_gmail'
    result['reconnect_required'] = (
        not result['configuration_available']
        or not result['connected']
        or result['authorization_status'] in {'grant_unreadable', 'reconnect_required'}
    )
    return Response(result)


@never_cache
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def reconnect(request):
    return _begin_authorization(request, reconnect=True)


@never_cache
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def providers(request):
    inputs = CompanyInput(data=request.query_params)
    inputs.is_valid(raise_exception=True)
    try:
        status = oauth.grant_status(request.user.pk, inputs.validated_data['company_id'])
    except oauth.GoogleError as exc:
        return _error(exc)
    status['configuration_available'] = oauth.configuration_status()
    return Response({'providers': catalog(status)})
