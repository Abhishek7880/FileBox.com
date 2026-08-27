from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from apps.jobs.views import FileDownloadView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.tools.urls")),
    path("api/", include("apps.jobs.urls")),
    path("api/", include("apps.users.urls")),
    path("api/", include("apps.pdf_tools.urls")),
    path("files/<str:token>/download", FileDownloadView.as_view(), name="file-download"),
    path("", include("apps.core.urls")),
]

if settings.DEBUG and settings.STORAGE_BACKEND == "local":
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
