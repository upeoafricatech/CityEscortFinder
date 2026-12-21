import json
import re
import subprocess
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.db import transaction
from django.db.models import OuterRef, Subquery
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_safe
from drf_spectacular.utils import extend_schema
from rest_framework import filters, generics, serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.models import PlatformSettings, User
from config.throttling import MediaUploadThrottle

from .models import Profile, ProfileVideo
from .private_media import create_upload, read_media
from .views import DirectoryPagination

MAX_BYTES = 8 * 1024 * 1024
MAX_VIDEOS = 3


def validate_video(data):
    if len(data) < 12 or data[4:8] != b"ftyp":
        raise ValidationError({"video": "Choose an MP4 video."})
    try:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "upload.mp4"
            path.write_bytes(data)
            probe = subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-protocol_whitelist",
                    "file",
                    "-enable_drefs",
                    "0",
                    "-f",
                    "mov",
                    "-show_streams",
                    "-show_format",
                    "-of",
                    "json",
                    str(path),
                ],
                capture_output=True,
                check=True,
                timeout=5,
            )
            metadata = json.loads(probe.stdout)
            streams = metadata["streams"]
            video = [stream for stream in streams if stream["codec_type"] == "video"]
            valid = (
                0 < float(metadata["format"]["duration"]) <= 30
                and len(video) == 1
                and video[0]["codec_name"] == "h264"
                and not video[0].get("disposition", {}).get("attached_pic")
                and 0 < video[0]["width"] <= 1920
                and 0 < video[0]["height"] <= 1920
                and len(streams) <= 2
                and all(
                    stream["codec_type"] == "video"
                    or (
                        stream["codec_type"] == "audio"
                        and stream["codec_name"] == "aac"
                    )
                    for stream in streams
                )
            )
            if valid:
                destination = Path(directory) / "clean.mp4"
                subprocess.run(
                    [
                        "ffmpeg",
                        "-nostdin", "-xerror", "-threads", "1", "-max_pixels", "3686400",
                        "-v",
                        "error",
                        "-protocol_whitelist",
                        "file",
                        "-enable_drefs",
                        "0",
                        "-f",
                        "mov",
                        "-i",
                        str(path),
                        "-map",
                        "0:v:0",
                        "-map",
                        "0:a:0?",
                        "-map_metadata",
                        "-1",
                        "-map_metadata:s",
                        "-1",
                        "-map_chapters",
                        "-1",
                        "-t", "30",
                        "-vf", "scale=1080:1080:force_original_aspect_ratio=decrease:force_divisible_by=2",
                        "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
                        "-pix_fmt", "yuv420p", "-r", "30",
                        "-crf", "24", "-maxrate", "1850k", "-bufsize", "1850k",
                        "-c:a", "aac", "-ac", "2", "-b:a", "96k",
                        "-movflags",
                        "+faststart",
                        str(destination),
                    ],
                    capture_output=True,
                    check=True,
                    timeout=18,
                )
                if 0 < destination.stat().st_size <= MAX_BYTES:
                    return destination.read_bytes()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        pass
    raise ValidationError(
        {"video": "Use an H.264 MP4 up to 30 seconds and 1920 pixels per side."}
    )


class VideoUploadSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=80)
    consent = serializers.BooleanField()
    video = serializers.FileField()

    def validate_consent(self, value):
        if not value:
            raise ValidationError(
                "Confirm that this clip shows only you and that you consent to publication."
            )
        return value

    def validate_video(self, uploaded):
        if uploaded.size > MAX_BYTES:
            raise ValidationError({"video": "Choose a video no larger than 8 MB."})
        data = uploaded.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValidationError({"video": "Choose a video no larger than 8 MB."})
        from apps.profiles.scanning import check_source

        check_source(data)
        return validate_video(data)


class PrivateVideoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfileVideo
        fields = ["id", "title", "status", "created_at"]


class PublicVideoSerializer(serializers.ModelSerializer):
    whatsapp = serializers.SerializerMethodField()

    def get_whatsapp(self, obj) -> str | None:
        phone = obj.profile.public_phone
        return "https://wa.me/" + phone[1:] if phone else None

    poster_id = serializers.UUIDField(read_only=True, allow_null=True)
    profile_id = serializers.UUIDField()
    profile_slug = serializers.CharField(source="profile.slug", read_only=True)
    display_name = serializers.CharField(source="profile.display_name")
    city = serializers.CharField(source="profile.city.name")

    class Meta:
        model = ProfileVideo
        fields = ["id", "title", "profile_id", "profile_slug", "display_name", "city", "poster_id", "whatsapp"]


class PublicVideoList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicVideoSerializer
    pagination_class = DirectoryPagination
    queryset = ProfileVideo.objects.none()
    filter_backends = [filters.SearchFilter]
    search_fields = ["title", "profile__display_name", "profile__city__name"]

    def get_queryset(self):
        poster = Profile.objects.filter(pk=OuterRef("profile_id")).with_card_photo()
        return (
            ProfileVideo.published()
            .annotate(poster_id=Subquery(poster.values("card_photo_id")[:1]))
            .only("id", "title", "profile__slug", "profile__display_name", "profile__share_contact",
                  "profile__contact_phone", "profile__city__name")
            .select_related("profile__city")
        )


def can_upload(owner, profile):
    now = timezone.now()
    cutoff = now - timedelta(days=settings.VERIFICATION_VALID_DAYS)
    return (
        profile
        and profile.trashed_at is None
        and profile.moderation_status != Profile.Moderation.RESTRICTED
        and owner.is_active
        and owner.email_verified_at
        and owner.adult_policy_acknowledged_at
        and profile.age_verified_at
        and cutoff < profile.age_verified_at <= now
        and profile.identity_verified_at
        and cutoff < profile.identity_verified_at <= now
    )


class OwnerVideoList(generics.ListCreateAPIView):
    serializer_class = PrivateVideoSerializer
    parser_classes = [MultiPartParser]
    throttle_classes = [MediaUploadThrottle]
    upload_kind = "video"

    def get_queryset(self):
        return ProfileVideo.objects.filter(profile__owner=self.request.user, profile__trashed_at__isnull=True).defer(
            "data"
        )

    @extend_schema(
        request=VideoUploadSerializer, responses={201: PrivateVideoSerializer}
    )
    def post(self, request, *args, **kwargs):
        if not PlatformSettings.upload_policy()["video_uploads_enabled"]:
            raise PermissionDenied("Video uploads are currently unavailable.")
        profile = Profile.objects.filter(owner=request.user).first()
        if not can_upload(request.user, profile):
            raise PermissionDenied(
                "Video uploads require a listing in good standing and verified email, age and identity."
            )
        if profile.videos.count() >= MAX_VIDEOS:
            raise ValidationError({"video": "Remove a video before adding another."})
        upload = VideoUploadSerializer(data=request.data)
        upload.is_valid(raise_exception=True)
        with transaction.atomic():
            if not PlatformSettings.upload_policy()["video_uploads_enabled"]:
                raise PermissionDenied("Video uploads are currently unavailable.")
            owner = get_object_or_404(
                User.objects.select_for_update(), pk=request.user.pk
            )
            profile = get_object_or_404(
                Profile.objects.select_for_update(), pk=profile.pk
            )
            if not can_upload(owner, profile):
                raise PermissionDenied(
                    "Video uploads require a listing in good standing and verified email, age and identity."
                )
            if profile.videos.count() >= MAX_VIDEOS:
                raise ValidationError(
                    {"video": "Remove a video before adding another."}
                )
            video = create_upload(
                ProfileVideo,
                profile=profile,
                title=upload.validated_data["title"],
                data=upload.validated_data["video"],
                consented_at=timezone.now(),
            )
        return Response(self.get_serializer(video).data, status=201)


class OwnerVideoDetail(generics.DestroyAPIView):
    serializer_class = PrivateVideoSerializer

    def get_queryset(self):
        return ProfileVideo.objects.filter(profile__owner=self.request.user, profile__trashed_at__isnull=True).defer(
            "data"
        )


def serve_video(request, video):
    data = read_media(video)
    length = len(data)
    match = re.fullmatch(
        r"bytes=([0-9]{0,12})-([0-9]{0,12})", request.headers.get("Range", "")
    )
    status = 200
    headers = {
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Content-Disposition": 'inline; filename="profile-video.mp4"',
    }
    if match and any(match.groups()):
        first, last = match.groups()
        start = int(first) if first else max(0, length - int(last))
        end = min(length - 1, int(last)) if first and last else length - 1
        if start > end:
            headers["Content-Range"] = f"bytes */{length}"
            return HttpResponse(status=416, headers=headers)
        headers["Content-Range"] = f"bytes {start}-{end}/{length}"
        data = data[start : end + 1]
        status = 206
    headers["Content-Length"] = str(len(data))
    return HttpResponse(
        b"" if request.method == "HEAD" else data,
        status=status,
        content_type="video/mp4",
        headers=headers,
    )


@require_safe
def public_video_file(request, pk):
    return serve_video(request, get_object_or_404(ProfileVideo.published(), pk=pk))
