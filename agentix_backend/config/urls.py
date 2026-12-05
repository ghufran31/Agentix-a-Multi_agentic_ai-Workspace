"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('dev/supervisor/', include('orchestrator.console_urls')),
    path('api/v1/accounts/', include('accounts.urls')),
    path('api/v1/companies/', include('companies.urls')),
    path('api/v1/workforce/', include('workforce.urls')),
    path('api/v1/documents/', include('documents.urls')),
    path('api/v1/integrations/', include('integrations.urls')),
    path('api/v1/agents/', include('agents.urls')),
    path('api/v1/workspace/', include('orchestrator.workspace_urls')),
    path('api/v1/projects/', include('projects.urls')),
    path('api/v1/recommendations/', include('recommendations.urls')),
]

if settings.DEBUG:
    urlpatterns += staticfiles_urlpatterns()
