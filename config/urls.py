from django.contrib import admin
from django.http import FileResponse, Http404, JsonResponse
from django.urls import include, path, re_path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
)

from config.settings import FRONTEND_DIST_DIR

FRONTEND_INDEX = FRONTEND_DIST_DIR / "index.html"


def frontend_app(request, **kwargs):
    if not FRONTEND_INDEX.is_file():
        raise Http404("The production frontend bundle is not available.")
    return FileResponse(FRONTEND_INDEX.open("rb"), content_type="text/html")


def home(request):
    if FRONTEND_INDEX.is_file():
        return frontend_app(request)
    return JsonResponse(
        {
            "status": "success",
            "message": "Rental Marketplace API is running",
            "documentation": "/api/docs/",
            "admin": "/admin/",
            "api_version": "v1",
        }
    )


urlpatterns = [
    path("", home, name="home"),
    path("admin/", admin.site.urls),
    path("api/v1/", include("config.foundation.urls")),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("workspaces.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    re_path(
        r"^(?:login|register|verify-email|resend-verification|forgot-password|reset-password|app(?:/.*)?)$",
        frontend_app,
        name="frontend-app",
    ),
]
