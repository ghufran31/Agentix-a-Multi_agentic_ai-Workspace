from urllib.parse import urlsplit

from django.conf import settings
from django.views.decorators.cache import never_cache
from rest_framework import permissions, serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import google_oauth as oauth


COOKIE = 'agentix_google_oauth_state'


def _cookie_path():
    return urlsplit(settings.GOOGLE_OAUTH_REDIRECT_URI).path or '/'


def _error(exc):
    return Response({'code': exc.code}, status=exc.status)


class CompanyInput(serializers.Serializer):
    company_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)


class AuthorizeInput(CompanyInput):
    access = serializers.ChoiceField(choices=['read', 'send'], default='read')


@never_cache
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def authorize(request):
    inputs = AuthorizeInput(data=request.data)
    inputs.is_valid(raise_exception=True)
    scope = {'read': oauth.GMAIL_READ, 'send': oauth.GMAIL_SEND}[inputs.validated_data['access']]
    try:
        url, browser_state = oauth.begin(request.user.pk, inputs.validated_data['company_id'], scope)
    except oauth.GoogleError as exc:
        return _error(exc)
    response = Response({'authorization_url': url})
    response.set_cookie(COOKIE, browser_state, max_age=600, httponly=True,
                        secure=urlsplit(settings.GOOGLE_OAUTH_REDIRECT_URI).scheme == 'https',
                        samesite='Lax', path=_cookie_path())
    return response


@never_cache
@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def callback(request):
    try:
        oauth.complete(request.query_params.get('state'), request.COOKIES.get(COOKIE),
                       request.query_params.get('code'))
    except oauth.GoogleError as exc:
        response = _error(exc)
    else:
        response = Response({'connected': True})
    response.delete_cookie(COOKIE, path=_cookie_path(), samesite='Lax')
    response['Referrer-Policy'] = 'no-referrer'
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
