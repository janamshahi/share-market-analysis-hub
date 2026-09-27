from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from news.admin import admin_site

urlpatterns = [
    path('admin/', admin_site.urls),
    path('', include('news.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
