"""
URL configuration for news_project project.
"""
from django.contrib import admin
from django.urls import path, include
from django.views.generic.base import RedirectView
from django.templatetags.static import static as static_tag
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    # Serve favicon at /favicon.ico to avoid 404s when browsers request it
    path('favicon.ico', RedirectView.as_view(url=static_tag('favicon.svg'), permanent=True)),
    path('', include('news.urls')),
    path('api/', include('news.api_urls')),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
