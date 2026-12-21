from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from . import review_alerts
from .platform_settings import asset
from .staff_access import owner_signup


@never_cache
@require_safe
def owner_session(request):
    return JsonResponse({"signed_in": admin.site.has_permission(request)})


urlpatterns = [
    path("admin/alerts/", admin.site.admin_view(review_alerts.alerts), name="owner-alerts"),
    path("admin/alerts/device/", admin.site.admin_view(review_alerts.device), name="owner-alert-device"),
    path("admin/manifest.webmanifest", review_alerts.manifest),
    path("admin/sw.js", review_alerts.worker),
    path("admin/brand/<slug:kind>/", asset, name="owner-brand-asset"),
    path("admin/session/", owner_session, name="owner-session"),
    path("admin/signup/", owner_signup, name="owner-signup"),
    path("admin/", admin.site.urls),
]
