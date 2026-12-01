from django.urls import path

from .workspace_views import ConversationDetail, ConversationList, MessageList, RunControl, RunDetail, RunList

urlpatterns = [
    path('companies/<int:company_id>/conversations/', ConversationList.as_view(), name='workspace-conversations'),
    path('companies/<int:company_id>/conversations/<uuid:pk>/', ConversationDetail.as_view(), name='workspace-conversation'),
    path('companies/<int:company_id>/conversations/<uuid:pk>/messages/', MessageList.as_view(), name='workspace-messages'),
    path('companies/<int:company_id>/conversations/<uuid:pk>/runs/', RunList.as_view(), name='workspace-runs'),
    path('companies/<int:company_id>/conversations/<uuid:pk>/runs/<uuid:run_id>/',
         RunDetail.as_view(), name='workspace-run'),
    path('companies/<int:company_id>/conversations/<uuid:pk>/runs/<uuid:run_id>/actions/',
         RunControl.as_view(), name='workspace-run-actions'),
]
