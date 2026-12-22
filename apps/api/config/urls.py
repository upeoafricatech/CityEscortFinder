from uuid import uuid4

from django.conf import settings
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path
from django.views.decorators.http import require_safe
from drf_spectacular.views import SpectacularAPIView
from rest_framework.permissions import AllowAny

from apps.announcements.views import (
    AnnouncementList,
    DashboardInbox,
    MarkDashboardNoticeRead,
)
from apps.locations.agencies import (
    FeaturedAgencies,
    MassageAgencyDetail,
    MassageAgencyList,
)
from apps.locations.agency_workspace import AgencyWorkspace
from apps.locations.gallery import GalleryFile, GalleryUploads, public_gallery_photo
from apps.locations.roster_media import MemberFile, MemberUploads, public_member_media
from apps.locations.safeguarding import AgencyReport, SafetyRequest, WithdrawConsent
from apps.locations.views import LocationAddition, LocationCatalog, LocationList
from apps.profiles.photos import OwnerPhotoDetail, OwnerPhotoList, public_photo_file
from apps.profiles.services import ListingServiceCatalog
from apps.profiles.videos import (
    OwnerVideoDetail,
    OwnerVideoList,
    PublicVideoList,
    public_video_file,
)
from apps.profiles.views import (
    ClaimMembershipBonus,
    FeaturedProfileList,
    ProfileDetail,
    ProfileDetailBySlug,
    ProfileDraft,
    ProfileList,
    ProfileReport,
    ProfileSubmit,
    SubmitProfileReview,
)
from apps.subscriptions.checkout import MyTillCheckout, SandboxCheckout
from apps.subscriptions.daraja_callback import daraja_sandbox_callback
from apps.subscriptions.push import Devices
from apps.subscriptions.views import (
    MyBillingPreferences,
    MyMembershipReceiptImage,
    MyMembershipReceipts,
    PricingList,
    PricingPreviewList,
)
from config.platform_settings import asset, measurement_frame, public_brand


@require_safe
def live(request):
    return JsonResponse({"status": "ok"})


@require_safe
def ready(request):
    from apps.profiles.private_media import check_storage

    try:
        check_storage()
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
    path("api/v1/massage-agencies/<int:pk>/report/", AgencyReport.as_view()),
    path("api/v1/safety/report/", SafetyRequest.as_view()),
    path("api/v1/safety/withdraw/", WithdrawConsent.as_view()),
    path("api/v1/brand/", public_brand, name="public-brand"),
    path("api/v1/measurement/<slug:page>/", measurement_frame, name="public-measurement"),
    path("api/v1/brand/<slug:kind>/", asset, name="brand-asset"),
    path("health/live", live),
    path("health/ready", ready),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path(
        "api/v1/listing-services/",
        ListingServiceCatalog.as_view(),
        name="listing-services",
    ),
    path("api/v1/videos/", PublicVideoList.as_view(), name="videos"),
    path("api/v1/videos/<uuid:pk>/file/", public_video_file, name="public-video-file"),
    path("api/v1/photos/<uuid:pk>/file/", public_photo_file, name="public-photo-file"),
    path("api/v1/profile/me/photos/", OwnerPhotoList.as_view(), name="owner-photos"),
    path(
        "api/v1/profile/me/photos/<uuid:pk>/",
        OwnerPhotoDetail.as_view(),
        name="owner-photo-delete",
    ),
    path("api/v1/profile/me/videos/", OwnerVideoList.as_view(), name="owner-videos"),
    path(
        "api/v1/profile/me/videos/<uuid:pk>/",
        OwnerVideoDetail.as_view(),
        name="owner-video-delete",
    ),
    path("api/v1/announcements/", AnnouncementList.as_view(), name="announcements"),
    path("api/v1/notifications/device/", Devices.as_view()),
    path("api/v1/notifications/", DashboardInbox.as_view(), name="dashboard-notifications"),
    path("api/v1/notifications/<str:kind>/<int:pk>/read/", MarkDashboardNoticeRead.as_view(), name="read-dashboard-notification"),
    path("api/v1/pricing/", PricingList.as_view(), name="pricing"),
    path("api/v1/billing/daraja/live/callback/<uuid:payment_id>/", daraja_sandbox_callback,
         {"live": True}, name="daraja-live-callback"),
    path("api/v1/billing/daraja/sandbox/callback/<uuid:payment_id>/", daraja_sandbox_callback, name="daraja-sandbox-callback"),
    path("api/v1/billing/me/stk/", SandboxCheckout.as_view()),
    path("api/v1/billing/me/mpesa-till/", MyTillCheckout.as_view(), name="my-mpesa-till"),
    path("api/v1/billing/me/preferences/", MyBillingPreferences.as_view(), name="my-billing-preferences"),
    path("api/v1/billing/me/receipts/", MyMembershipReceipts.as_view(), name="my-membership-receipts"),
    path("api/v1/billing/me/receipts/<int:pk>/png/", MyMembershipReceiptImage.as_view(), name="my-membership-receipt-png"),
    path(
        "api/v1/massage-agencies/", MassageAgencyList.as_view(), name="massage-agencies"
    ),
    path(
        "api/v1/massage-agencies/featured/",
        FeaturedAgencies.as_view(),
        name="featured-agencies",
    ),
    path(
        "api/v1/massage-agencies/<int:pk>/",
        MassageAgencyDetail.as_view(),
        name="agency-detail",
    ),
    path("api/v1/agency-gallery/<uuid:pk>/", public_gallery_photo),
    path("api/v1/agency-workspace/gallery/", GalleryUploads.as_view()),
    path("api/v1/agency-workspace/gallery/<uuid:pk>/", GalleryFile.as_view()),
    path("api/v1/agency-media/<uuid:pk>/", public_member_media, name="agency-media"),
    path("api/v1/agency-workspace/<int:entry_id>/<str:collection>/", MemberUploads.as_view()),
    path("api/v1/agency-workspace/<int:entry_id>/<str:collection>/<uuid:pk>/", MemberFile.as_view()),
    path(
        "api/v1/agency-workspace/", AgencyWorkspace.as_view(), name="agency-workspace"
    ),
    path("api/v1/locations/", LocationList.as_view(), name="locations"),
    path(
        "api/v1/location-catalog/", LocationCatalog.as_view(), name="location-catalog"
    ),
    path(
        "api/v1/location-catalog/add/",
        LocationAddition.as_view(),
        name="location-addition",
    ),
    path("api/v1/profile/me/", ProfileDraft.as_view(), name="profile-draft"),
    path("api/v1/profile/me/membership-bonus/", ClaimMembershipBonus.as_view(), name="claim-membership-bonus"),
    path("api/v1/profile/me/submit/", ProfileSubmit.as_view(), name="profile-submit"),
    path("api/v1/profiles/", ProfileList.as_view(), name="profiles"),
    path(
        "api/v1/profiles/featured/",
        FeaturedProfileList.as_view(),
        name="featured-profiles",
    ),
    path("api/v1/profiles/<uuid:pk>/", ProfileDetail.as_view(), name="profile-detail"),
    path(
        "api/v1/profiles/by-slug/<str:slug>/",
        ProfileDetailBySlug.as_view(),
        name="profile-detail-by-slug",
    ),
    path(
        "api/v1/profiles/<uuid:pk>/report/",
        ProfileReport.as_view(),
        name="profile-report",
    ),
    path(
        "api/v1/profiles/<uuid:pk>/reviews/",
        SubmitProfileReview.as_view(),
        name="profile-review-submit",
    ),
    path(
        "api/v1/schema/",
        SpectacularAPIView.as_view(permission_classes=[AllowAny]),
        name="schema",
    ),
]
if settings.CONSOLE_ENABLED:
    urlpatterns.append(path("", include("config.owner_urls")))
if settings.DEBUG:
    from apps.locations.local_preview import local_agency, preview_file
    from apps.profiles.local_cards import local_cards

    urlpatterns += [
        path("internal/local-cards/", local_cards),
        path("internal/local-cards/<slug:key>.<str:ext>", local_cards),
        path("internal/local-agency/", local_agency),
        path("api/v1/local-agency-media/<uuid:pk>/", preview_file),
        *staticfiles_urlpatterns(),
    ]
    if settings.PRICING_PREVIEW:
        urlpatterns.append(path("internal/pricing-preview/", PricingPreviewList.as_view()))
