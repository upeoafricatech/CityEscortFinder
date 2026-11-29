from django.conf import settings
from django.db import models, transaction
from django.db.models.functions import MD5, Cast, Concat
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.models import User
from apps.locations.models import Area, City
from apps.locations.views import AreaSerializer, CitySerializer
from apps.subscriptions.models import MembershipPlan

from .models import ContentReport, Profile, birthday_cutoff


class DraftSerializer(serializers.ModelSerializer):
    city = serializers.PrimaryKeyRelatedField(
        queryset=City.objects.filter(region__country__enabled=True),
        allow_null=True,
        required=False,
    )
    area = serializers.PrimaryKeyRelatedField(
        queryset=Area.objects.filter(city__region__country__enabled=True),
        allow_null=True,
        required=False,
    )
    published = serializers.SerializerMethodField()
    active_membership = serializers.SerializerMethodField()
    video_uploads_enabled = serializers.SerializerMethodField()

    class Meta:
        model = Profile
        fields = [
            "id",
            "display_name",
            "introduction",
            "gender",
            "show_age",
            "city",
            "area",
            "publication_consent",
            "paused",
            "age_verified_at",
            "identity_verified_at",
            "moderation_status",
            "published",
            "active_membership",
            "video_uploads_enabled",
        ]
        read_only_fields = [
            "id",
            "age_verified_at",
            "identity_verified_at",
            "moderation_status",
        ]

    def validate(self, attrs):
        city = attrs.get("city", self.instance.city)
        if "area" not in attrs and "city" in attrs and city != self.instance.city:
            attrs["area"] = None
        area = attrs.get("area", self.instance.area)
        if area is not None and (city is None or area.city_id != city.pk):
            raise serializers.ValidationError(
                {"area": "Choose a neighbourhood in the selected town."}
            )
        return attrs

    def get_published(self, profile) -> bool:
        return Profile.objects.published().filter(pk=profile.pk).exists()

    def get_video_uploads_enabled(self, profile) -> bool:
        return settings.VIDEO_UPLOADS_ENABLED

    def get_active_membership(self, profile) -> bool:
        return (
            Profile.objects.with_active_membership()
            .filter(pk=profile.pk, active_membership=True)
            .exists()
        )


class PublicProfileSerializer(serializers.ModelSerializer):
    city = CitySerializer()
    area = AreaSerializer(allow_null=True)
    directory_tier = serializers.ChoiceField(
        choices=MembershipPlan.DirectoryTier, allow_blank=True, read_only=True
    )
    age = serializers.IntegerField(source="public_age", allow_null=True, read_only=True)

    class Meta:
        model = Profile
        fields = [
            "id",
            "display_name",
            "introduction",
            "gender",
            "directory_tier",
            "age",
            "city",
            "area",
        ]


class ReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentReport
        fields = ["reason", "details"]


class DirectoryPagination(PageNumberPagination):
    page_size = 24


class ProfileDraft(generics.GenericAPIView):
    serializer_class = DraftSerializer

    @extend_schema(responses=DraftSerializer(allow_null=True))
    def get(self, request):
        profile = Profile.objects.filter(owner=request.user).first()
        if profile is None:
            return JsonResponse(None, safe=False)
        return Response(self.get_serializer(profile).data)

    @transaction.atomic
    def put(self, request):
        owner = (
            User.objects.select_for_update()
            .filter(pk=request.user.pk, is_active=True)
            .first()
        )
        if owner is None:
            return Response(
                {"detail": "Account is unavailable."}, status=status.HTTP_403_FORBIDDEN
            )
        profile, _ = Profile.objects.select_for_update().get_or_create(owner=owner)
        data = self.get_serializer(profile, data=request.data)
        data.is_valid(raise_exception=True)
        reviewed_fields = {"display_name", "introduction", "city", "area", "gender"}
        content_changed = any(
            getattr(profile, field) != value
            for field, value in data.validated_data.items()
            if field in reviewed_fields
        )
        next_status = profile.moderation_status
        if content_changed and next_status in {
            Profile.Moderation.APPROVED,
            Profile.Moderation.PENDING,
        }:
            next_status = Profile.Moderation.DRAFT
        data.save(moderation_status=next_status)
        return Response(data.data)

    @extend_schema(request=None, responses={204: None})
    @transaction.atomic
    def delete(self, request):
        owner = (
            User.objects.select_for_update()
            .filter(pk=request.user.pk, is_active=True)
            .first()
        )
        if owner is None:
            return Response(
                {"detail": "Account is unavailable."}, status=status.HTTP_403_FORBIDDEN
            )
        Profile.objects.filter(owner=owner).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DirectoryDemographics(serializers.Serializer):
    gender = serializers.ChoiceField(
        choices=Profile.Gender, required=False, allow_blank=True
    )
    age_min = serializers.IntegerField(min_value=18, max_value=120, required=False)
    age_max = serializers.IntegerField(min_value=18, max_value=120, required=False)

    def validate(self, attrs):
        if attrs.get("age_min", 18) > attrs.get("age_max", 120):
            raise serializers.ValidationError(
                {"age_max": "Enter an age at least as high as the minimum."}
            )
        return attrs


class ProfileList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicProfileSerializer
    pagination_class = DirectoryPagination

    @extend_schema(
        parameters=[
            OpenApiParameter("tier", str, enum=MembershipPlan.DirectoryTier.values),
            OpenApiParameter("country", str, description="Two-letter country code"),
            OpenApiParameter("region", int, description="County or region identifier"),
            OpenApiParameter("city", str, description="City UUID"),
            OpenApiParameter("area", str, description="Neighbourhood UUID"),
            OpenApiParameter("gender", str, enum=Profile.Gender.values),
            OpenApiParameter(
                "age_min", int, description="Minimum displayed age (18 to 120)"
            ),
            OpenApiParameter(
                "age_max", int, description="Maximum displayed age (18 to 120)"
            ),
            OpenApiParameter("q", str, description="Profile name"),
            OpenApiParameter("sort", str, enum=["recent", "name"]),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        tier = self.request.query_params.get("tier")
        if tier:
            tier = serializers.ChoiceField(
                choices=MembershipPlan.DirectoryTier
            ).run_validation(tier)
        queryset = (
            Profile.objects.published(tier=tier)
            .with_directory_tier()
            .select_related("city__region__country", "area__parent")
            .order_by("id")
        )
        country = self.request.query_params.get("country")
        city = self.request.query_params.get("city")
        region = self.request.query_params.get("region")
        area = self.request.query_params.get("area")
        search = self.request.query_params.get("q")
        sort = self.request.query_params.get("sort")
        if country:
            queryset = queryset.filter(city__region__country_id=country.upper())
        if city:
            queryset = queryset.filter(
                city_id=serializers.UUIDField().run_validation(city)
            )
        if region:
            region_id = serializers.IntegerField(
                min_value=1, max_value=2**63 - 1
            ).run_validation(region)
            queryset = queryset.filter(city__region_id=region_id)
        if area:
            area_id = serializers.UUIDField().run_validation(area)
            queryset = queryset.filter(
                models.Q(area_id=area_id) | models.Q(area__parent_id=area_id)
            )
        filters = DirectoryDemographics(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        gender = filters.validated_data.get("gender")
        if gender:
            queryset = queryset.filter(gender=gender)
        minimum = filters.validated_data.get("age_min")
        maximum = filters.validated_data.get("age_max")
        if minimum is not None or maximum is not None:
            today = timezone.localdate()
            queryset = queryset.filter(
                show_age=True,
                verified_birth_date__lte=birthday_cutoff(
                    today, minimum if minimum is not None else 18
                ),
                verified_birth_date__gt=birthday_cutoff(
                    today, (maximum if maximum is not None else 120) + 1
                ),
            )
        if search:
            term = serializers.CharField(
                max_length=60, allow_blank=True
            ).run_validation(search)
            queryset = queryset.filter(display_name__icontains=term)
        if sort == "recent":
            queryset = queryset.order_by("-created_at", "id")
        elif sort == "name":
            queryset = queryset.order_by("display_name", "id")
        return queryset


class FeaturedProfilePagination(PageNumberPagination):
    page_size = 100


class FeaturedProfileList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicProfileSerializer
    pagination_class = FeaturedProfilePagination

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "tier", str, enum=["all", *MembershipPlan.DirectoryTier.values]
            ),
            OpenApiParameter(
                "shuffle", int, description="Shuffle seed (1 to 2147483647)"
            ),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        tier = params.get("tier")
        seed = params.get("shuffle")
        now = timezone.now()
        queryset = (
            Profile.objects.published(at=now)
            .with_directory_tier(at=now)
            .select_related("city__region__country", "area__parent")
        )
        if tier is None:
            queryset = queryset.exclude(directory_tier="")
        elif tier != "all":
            tier = serializers.ChoiceField(
                choices=MembershipPlan.DirectoryTier
            ).run_validation(tier)
            queryset = queryset.filter(directory_tier=tier)
        if seed is not None:
            seed = serializers.IntegerField(
                min_value=1, max_value=2**31 - 1
            ).run_validation(seed)
            shuffle_key = MD5(
                Concat(
                    models.Value(f"{seed}:"),
                    Cast("id", output_field=models.CharField()),
                )
            )
            return queryset.order_by("-directory_tier", shuffle_key, "id")
        return queryset.order_by("-directory_tier", "-created_at", "id")


class ProfileDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicProfileSerializer

    def get_queryset(self):
        return (
            Profile.objects.published()
            .with_directory_tier()
            .select_related("city__region__country", "area__parent")
        )


@method_decorator(csrf_protect, name="dispatch")
class ProfileReport(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = ReportSerializer
    queryset = Profile.objects.none()
    throttle_scope = "report"

    @extend_schema(responses={201: None})
    def post(self, request, pk):
        profile = get_object_or_404(Profile.objects.published(), pk=pk)
        report = self.get_serializer(data=request.data)
        report.is_valid(raise_exception=True)
        report.save(profile=profile)
        return Response(status=status.HTTP_201_CREATED)
