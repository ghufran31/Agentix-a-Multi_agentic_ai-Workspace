from django.urls import path

from . import google_views
from .views import ConnectionDetailView, ConnectionListCreateView


urlpatterns = [
    path('google/authorize/', google_views.authorize, name='google-authorize'),
    path('google/reconnect/', google_views.reconnect, name='google-reconnect'),
    path('google/handoff/', google_views.handoff, name='google-handoff'),
    path('google/callback/', google_views.callback, name='google-callback'),
    path('google/connection/', google_views.connection, name='google-connection'),
    path('google/health/', google_views.health, name='google-health'),
    path('providers/', google_views.providers, name='provider-catalog'),
    path('', ConnectionListCreateView.as_view(), name='connection-list'),
    path('<int:pk>/', ConnectionDetailView.as_view(), name='connection-detail'),
]
