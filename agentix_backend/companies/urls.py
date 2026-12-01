from django.urls import path

from .dashboard import CompanyDashboardView
from .views import (
    CompanyDetailView,
    CompanyListCreateView,
    CompanyMembersView,
)


urlpatterns = [
    path('', CompanyListCreateView.as_view(), name='company-list-create'),
    path('<int:pk>/', CompanyDetailView.as_view(), name='company-detail'),
    path('<int:pk>/dashboard/', CompanyDashboardView.as_view(), name='company-dashboard'),
    path('<int:pk>/members/', CompanyMembersView.as_view(), name='company-members'),
]
