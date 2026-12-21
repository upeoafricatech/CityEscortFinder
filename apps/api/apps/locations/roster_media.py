from uuid import UUID

from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_safe
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import PolymorphicProxySerializer, extend_schema
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import PlatformSettings
from apps.profiles.photos import PhotoSerializer, PhotoUploadSerializer, serve_photo
from apps.profiles.private_media import create_upload, read_media
from apps.profiles.videos import (
    MAX_VIDEOS,
    PrivateVideoSerializer,
    VideoUploadSerializer,
    serve_video,
)

from .agencies import PublicAgencyRosterSerializer, current_checks
from .local_preview import local_entry
from .models import AgencyRosterEntry, AgencyRosterMedia, MassageAgency


def accept_replacement(item):
    """Call inside the review transaction with the replacement locked."""
    read_media(item)
    original = get_object_or_404(
        AgencyRosterMedia.objects.select_for_update().defer("data"), entry_id=item.entry_id,
        pk=item.replaces_id, status="approved", kind=item.kind, replaces=None,
    )
    if item.kind == "main":
        original.kind = "portfolio"
        original.save(update_fields=["kind"])
    item.replaces = None
    item.save(update_fields=["replaces"])
    original.delete()


def serve_media(request, item):
    return (serve_video if item.kind == "video" else serve_photo)(request, item)


def owned_entry(user, entry_id, lock=False):
    rows = AgencyRosterEntry.objects.filter(
        agency__owner=user, profile__isnull=True,
        status__in=["active", "review"],
    )
    if lock:
        rows = rows.select_for_update(of=("self",))
    entry = get_object_or_404(rows, pk=entry_id)
    if not entry.permission_at and not local_entry(entry):
        raise Http404
    return entry


def collection_items(entry, collection):
    if collection == "photos":
        return entry.media.exclude(kind="video")
    if collection == "videos":
        return entry.media.filter(kind="video")
    raise Http404


def summary(item):
    info = {"title": item.title} if item.kind == "video" else {"kind": item.kind}
    return {"id": item.pk, "status": item.status, "replaces": item.replaces_id, **info}


def check_upload(user, entry, kind, replaces=None):
    option = "video_uploads_enabled" if kind == "video" else "photo_uploads_enabled"
    if not PlatformSettings.upload_policy(agency=True)[option]:
        raise PermissionDenied("Agency video uploads are paused." if kind == "video" else "Agency photo uploads are paused.")
    if not (user.is_active and user.email_verified_at
            and user.adult_policy_acknowledged_at):
        raise PermissionDenied("Uploads require a confirmed, active agency account.")
    if kind == "video" and not local_entry(entry) and not (entry.age_verified and entry.identity_verified and entry.consent_verified and current_checks(entry)):
        raise PermissionDenied("Staff must verify this person’s age and identity before video upload.")
    limits = {"main": 1, "portfolio": 10, "video": MAX_VIDEOS}
    if kind not in limits:
        raise ValidationError("Choose a main or portfolio photo.")
    if replaces:
        try:
            target = UUID(str(replaces))
        except ValueError:
            raise ValidationError("Invalid replacement file.")
        if not entry.media.filter(pk=target, kind=kind, status="approved", replaces=None, replacement=None).exists():
            raise ValidationError("The original file changed or already has a replacement. Refresh the gallery.")
        return target
    if entry.media.filter(kind=kind, replaces=None).count() >= limits[kind]:
        raise ValidationError("Remove an existing file to make space first.")


def media_schema(many=False):
    return PolymorphicProxySerializer(
        component_name="AgencyMemberMedia", serializers=[PhotoSerializer, PrivateVideoSerializer],
        resource_type_field_name=None, many=many,
    )


class MemberUploads(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]
    throttle_scope = "video_upload"

    def get_throttles(self):
        # Opening a gallery should not consume the transcoding quota.
        return super().get_throttles() if self.request.method == "POST" else []

    @extend_schema(operation_id="agency_member_media_list", responses=media_schema(many=True))
    def get(self, request, entry_id, collection):
        items = collection_items(owned_entry(request.user, entry_id), collection)
        return Response([summary(item) for item in items.defer("data")])

    @extend_schema(
        operation_id="agency_member_media_create",
        request=PolymorphicProxySerializer(
            component_name="AgencyMemberUpload", serializers=[PhotoUploadSerializer, VideoUploadSerializer],
            resource_type_field_name=None,
        ),
        responses={201: media_schema()},
    )
    def post(self, request, entry_id, collection):
        entry = owned_entry(request.user, entry_id)
        if collection not in ("photos", "videos"):
            raise Http404
        video = collection == "videos"
        kind = "video" if video else request.data.get("kind")
        replaces = request.data.get("replaces")
        check_upload(request.user, entry, kind, replaces)
        serializer = (VideoUploadSerializer if video else PhotoUploadSerializer)(data=request.data)
        serializer.is_valid(raise_exception=True)
        fields = serializer.validated_data
        with transaction.atomic():
            owner = get_object_or_404(get_user_model().objects.select_for_update(), pk=request.user.pk)
            current = owned_entry(owner, entry_id, lock=True)
            if current.revision != entry.revision:
                raise ValidationError("The listing changed. Reopen the profile and try again.")
            target = check_upload(owner, current, kind, replaces)
            item = create_upload(
                AgencyRosterMedia, entry=current,
                replaces_id=target, kind=kind, title=fields.get("title", ""), consented_at=timezone.now(),
                data=fields["video" if video else "photo"],
            )
        return Response(summary(item), status=201)


class MemberFile(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(operation_id="agency_member_media_retrieve", responses=OpenApiTypes.BINARY)
    def get(self, request, entry_id, collection, pk):
        items = collection_items(owned_entry(request.user, entry_id), collection)
        return serve_media(request, get_object_or_404(items.exclude(status="rejected"), pk=pk))

    @extend_schema(operation_id="agency_member_media_destroy", responses={204: None})
    @transaction.atomic
    def delete(self, request, entry_id, collection, pk):
        items = collection_items(owned_entry(request.user, entry_id, lock=True), collection)
        if items.filter(replaces_id=pk).exists():
            raise ValidationError("Remove the replacement first.")
        get_object_or_404(items.defer("data"), pk=pk).delete()
        return Response(status=204)


@require_safe
def public_member_media(request, pk):
    agency = get_object_or_404(
        MassageAgency.published(), roster__media__pk=pk, roster__media__status="approved",
    )
    entries = PublicAgencyRosterSerializer().managed(agency)
    item = get_object_or_404(AgencyRosterMedia, pk=pk, entry__in=entries, status="approved")
    return serve_media(request, item)
