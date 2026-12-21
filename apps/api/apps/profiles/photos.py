import subprocess

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_safe
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from apps.accounts.models import PlatformSettings, User
from config.throttling import MediaUploadThrottle

from .models import Profile, ProfilePhoto, ProfileVideo
from .private_media import create_upload, read_media

MAX_BYTES = 2 * 1024 * 1024


def clean_photo(data, square):
    if data.startswith(b"\xff\xd8\xff"):
        image_format = "jpeg_pipe"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        image_format = "png_pipe"
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        image_format = "webp_pipe"
    else:
        raise ValidationError("Choose a JPEG, PNG or WebP image.")
    scale = "scale=1024:1024:force_original_aspect_ratio=decrease"
    if square:
        scale = f"crop='min(iw,ih)':'min(iw,ih)',{scale}"
    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                "-threads",
                "1",
                "-protocol_whitelist",
                "pipe",
                "-max_pixels",
                "16000000",
                "-f",
                image_format,
                "-i",
                "pipe:0",
                "-map",
                "0:v:0",
                "-map_metadata",
                "-1",
                "-map_chapters",
                "-1",
                "-frames:v",
                "1",
                "-vf",
                scale,
                "-c:v",
                "libwebp",
                "-threads",
                "1",
                "-quality",
                "80",
                "-compression_level",
                "5",
                "-f",
                "image2pipe",
                "pipe:1",
            ],
            input=data,
            capture_output=True,
            check=True,
            timeout=5,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        result = b""
    if not result or len(result) > MAX_BYTES:
        raise ValidationError("Use a valid photo up to 16 megapixels and 2 MB.")
    return result


class PhotoUploadSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ProfilePhoto.Kind)
    consent = serializers.BooleanField()
    photo = serializers.FileField()

    def validate(self, attrs):
        if not attrs["consent"]:
            raise ValidationError(
                {
                    "consent": "Confirm that you appear alone and consent to publication after review."
                }
            )
        with attrs["photo"] as photo:
            data = photo.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValidationError({"photo": "Choose a photo no larger than 2 MB."})
        from apps.profiles.scanning import check_source

        check_source(data)
        attrs["photo"] = clean_photo(data, attrs["kind"] == ProfilePhoto.Kind.MAIN)
        return attrs


class PhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfilePhoto
        fields = ["id", "kind", "status"]


def can_save_draft_photo(owner, profile):
    return bool(
        profile
        and profile.trashed_at is None
        and profile.moderation_status != Profile.Moderation.RESTRICTED
        and owner.is_active
        and owner.email_verified_at
        and owner.adult_policy_acknowledged_at
    )


class OwnerPhotoList(generics.ListCreateAPIView):
    serializer_class = PhotoSerializer
    parser_classes = [MultiPartParser]
    throttle_classes = [MediaUploadThrottle]
    upload_kind = "photo"

    def get_queryset(self):
        return ProfilePhoto.objects.filter(profile__owner=self.request.user, profile__trashed_at__isnull=True).defer(
            "data"
        )

    @extend_schema(request=PhotoUploadSerializer, responses={201: PhotoSerializer})
    def post(self, request, *args, **kwargs):
        if not PlatformSettings.upload_policy()["photo_uploads_enabled"]:
            raise PermissionDenied("Photo uploads are currently unavailable.")
        profile = Profile.objects.filter(owner=request.user).first()
        if not can_save_draft_photo(request.user, profile):
            raise PermissionDenied(
                "Confirm your email and adult eligibility to save a photo to an available listing."
            )
        upload = PhotoUploadSerializer(data=request.data)
        upload.is_valid(raise_exception=True)
        data = upload.validated_data
        with transaction.atomic():
            if not PlatformSettings.upload_policy()["photo_uploads_enabled"]:
                raise PermissionDenied("Photo uploads are currently unavailable.")
            owner = get_object_or_404(
                User.objects.select_for_update(), pk=request.user.pk
            )
            profile = get_object_or_404(
                Profile.objects.select_for_update(), pk=profile.pk
            )
            if not can_save_draft_photo(owner, profile):
                raise PermissionDenied(
                    "Confirm your email and adult eligibility to save a photo to an available listing."
                )
            limit = 1 if data["kind"] == ProfilePhoto.Kind.MAIN else 10
            if profile.photos.filter(kind=data["kind"]).count() >= limit:
                raise ValidationError(
                    {"photo": "Remove a photo in this group before adding another."}
                )
            photo = create_upload(
                ProfilePhoto, profile=profile,
                kind=data["kind"], data=data["photo"], consented_at=timezone.now()
            )
        return Response(self.get_serializer(photo).data, status=201)


class OwnerPhotoDetail(generics.DestroyAPIView):
    serializer_class = PhotoSerializer

    def get_queryset(self):
        return ProfilePhoto.objects.filter(profile__owner=self.request.user, profile__trashed_at__isnull=True).defer(
            "data"
        )

    @extend_schema(responses={(200, mime): OpenApiTypes.BINARY for mime in ("image/webp", "image/jpeg")})
    def get(self, request, *args, **kwargs):
        photo = get_object_or_404(
            self.get_queryset().defer(None),
            pk=kwargs["pk"],
            status__in=(ProfileVideo.Status.APPROVED, ProfileVideo.Status.PENDING),
        )
        return serve_photo(request, photo)


def serve_photo(request, photo):
    data = read_media(photo)
    return HttpResponse(
        b"" if request.method == "HEAD" else data,
        content_type="image/webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else "image/jpeg",
        headers={
            "Content-Length": str(len(data)),
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "X-Content-Type-Options": "nosniff",
        },
    )


@require_safe
def public_photo_file(request, pk):
    return serve_photo(request, get_object_or_404(ProfilePhoto.published(), pk=pk))
