from uuid import uuid4

from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path
from django.views.decorators.http import require_safe
from drf_spectacular.views import SpectacularAPIView
from rest_framework.permissions import AllowAny

from apps.locations.agencies import MassageAgencyList
from apps.locations.views import LocationCatalog, LocationList
from apps.profiles.videos import (
    OwnerVideoDetail,
    OwnerVideoList,
    PublicVideoList,
    public_video_file,
)
from apps.profiles.views import (
    FeaturedProfileList,
    ProfileDetail,
    ProfileDraft,
    ProfileList,
    ProfileReport,
)
from apps.subscriptions.views import PricingList, PricingPreviewList


@require_safe
def live(request):
    return JsonResponse({"status": "ok"})


@require_safe
def ready(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        key = f"readiness:{uuid4()}"
        cache.set(key, "ok", timeout=5)
        if cache.get(key) != "ok":
            return JsonResponse({"status": "unavailable"}, status=503)
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("health/live", live),
    path("health/ready", ready),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/videos/", PublicVideoList.as_view(), name="videos"),
    path("api/v1/videos/<uuid:pk>/file/", public_video_file, name="public-video-file"),
    path("api/v1/profile/me/videos/", OwnerVideoList.as_view(), name="owner-videos"),
    path(
        "api/v1/profile/me/videos/<uuid:pk>/",
        OwnerVideoDetail.as_view(),
        name="owner-video-delete",
    ),
    path("api/v1/pricing/", PricingList.as_view(), name="pricing"),
    path(
        "api/v1/massage-agencies/", MassageAgencyList.as_view(), name="massage-agencies"
    ),
    path("api/v1/locations/", LocationList.as_view(), name="locations"),
    path(
        "api/v1/location-catalog/", LocationCatalog.as_view(), name="location-catalog"
    ),
    path("api/v1/profile/me/", ProfileDraft.as_view(), name="profile-draft"),
    path("api/v1/profiles/", ProfileList.as_view(), name="profiles"),
    path(
        "api/v1/profiles/featured/",
        FeaturedProfileList.as_view(),
        name="featured-profiles",
    ),
    path("api/v1/profiles/<uuid:pk>/", ProfileDetail.as_view(), name="profile-detail"),
    path(
        "api/v1/profiles/<uuid:pk>/report/",
        ProfileReport.as_view(),
        name="profile-report",
    ),
    path(
        "api/v1/schema/",
        SpectacularAPIView.as_view(permission_classes=[AllowAny]),
        name="schema",
    ),
]
if settings.DEBUG:
    urlpatterns += [
        path("internal/pricing-preview/", PricingPreviewList.as_view()),
        path("admin/", admin.site.urls),
        *staticfiles_urlpatterns(),
    ]
