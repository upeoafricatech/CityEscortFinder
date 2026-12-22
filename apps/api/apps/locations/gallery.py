from django.db import transaction
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import PlatformSettings
from apps.profiles.photos import MAX_BYTES, clean_photo, serve_photo
from apps.profiles.private_media import create_upload
from config.throttling import MediaUploadThrottle

from .models import AgencyPhoto, MassageAgency


class GalleryUpload(serializers.Serializer):
    photo = serializers.FileField()
    cover = serializers.BooleanField(default=False)
    permission = serializers.BooleanField()

    def validate_permission(self, value):
        if not value:
            raise ValidationError("Confirm you have permission to publish this photo.")
        return value


class GalleryUploads(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]
    throttle_classes = [MediaUploadThrottle]
    upload_kind = "photo"

    @extend_schema(request=GalleryUpload, responses={201: None})
    def post(self, request):
        user = request.user
        if not (user.is_active and user.email_verified_at and user.adult_policy_acknowledged_at
                and PlatformSettings.upload_policy(agency=True)["photo_uploads_enabled"]):
            raise PermissionDenied("Agency photo uploads are unavailable for this account.")
        agency = get_object_or_404(MassageAgency, owner=user)
        form = GalleryUpload(data=request.data)
        form.is_valid(raise_exception=True)
        raw = form.validated_data["photo"].read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValidationError("Choose a photo up to 2 MB.")
        from apps.profiles.scanning import check_source

        check_source(raw)
        data = clean_photo(raw, False)
        cover = form.validated_data["cover"]
        with transaction.atomic():
            agency = get_object_or_404(MassageAgency.objects.select_for_update(), pk=agency.pk, owner=user)
            if agency.gallery.filter(cover=cover).count() >= (1 if cover else 12):
                raise ValidationError("Remove the current cover." if cover else "The gallery holds 12 photos.")
            if not PlatformSettings.upload_policy(agency=True)["photo_uploads_enabled"]:
                raise PermissionDenied("Agency photo uploads are paused.")
            create_upload(AgencyPhoto, agency=agency, cover=cover, data=data)
        return Response(status=201)


class GalleryFile(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={(200, "image/webp"): OpenApiTypes.BINARY})
    def get(self, request, pk):
        return serve_photo(request, get_object_or_404(AgencyPhoto, pk=pk, agency__owner=request.user))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        get_object_or_404(AgencyPhoto, pk=pk, agency__owner=request.user).delete()
        return Response(status=204)


@require_safe
def public_gallery_photo(request, pk):
    from apps.profiles.scanning import cleared

    return serve_photo(request, get_object_or_404(
        cleared(AgencyPhoto.objects.all()), pk=pk, status="approved", agency__in=MassageAgency.published(),
    ))
