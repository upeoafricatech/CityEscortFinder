from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from . import console_auth, review_alerts
from .platform_settings import asset
from .staff_access import owner_signup


@never_cache
@require_safe
def owner_session(request):
    signed_in = admin.site.has_permission(request)
    expected = request.headers.get("X-Console-Account")
    return JsonResponse({"signed_in": signed_in and (expected is None or expected == str(request.user.pk))})


urlpatterns = [
    path("admin/factor/", console_auth.factor, name="console-factor"),
    path("admin/alerts/", admin.site.admin_view(review_alerts.alerts), name="owner-alerts"),
    path("admin/alerts/device/", admin.site.admin_view(review_alerts.device), name="owner-alert-device"),
    path("admin/manifest.webmanifest", review_alerts.manifest),
    path("admin/sw.js", review_alerts.worker),
    path("admin/brand/<slug:kind>/", asset, name="owner-brand-asset"),
    path("admin/session/", owner_session, name="owner-session"),
    path("admin/signup/", owner_signup, name="owner-signup"),
    path("admin/", admin.site.urls),
]
