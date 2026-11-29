from django.urls import path

from .views import CompanyDocumentDetailView, CompanyDocumentIndexView, CompanyDocumentListCreateView


urlpatterns = [
    path('<int:pk>/index/', CompanyDocumentIndexView.as_view(), name='document-index'),
    path('', CompanyDocumentListCreateView.as_view(), name='document-list'),
    path('<int:pk>/', CompanyDocumentDetailView.as_view(), name='document-detail'),
]
