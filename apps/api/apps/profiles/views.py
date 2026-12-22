from datetime import timedelta
from uuid import uuid4

from django.db import models, transaction
from django.db.models.functions import MD5, Cast, Concat
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_field
from rest_framework import generics, serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import ListingOnboarding, PlatformSettings, User
from apps.locations.contact import calling_code_for_country, normalize_whatsapp_number
from apps.locations.models import Area, City, Country
from apps.locations.views import AreaSerializer, CitySerializer
from apps.subscriptions.models import MembershipPlan, Subscription
from apps.subscriptions.terms import bonus_receipt, extend_with_bonus, membership_window

from .introductions import render_introduction
from .models import (
    ContentReport,
    IntroductionTemplate,
    ListingService,
    Profile,
    ProfilePhoto,
    ProfileReview,
    ProfileVideo,
    birthday_cutoff,
)

MEETING_PREFERENCES = ("incall", "outcall")


class SpokenLanguageSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=40)
    level = serializers.ChoiceField(
        choices=["basic", "conversational", "fluent", "native"]
    )


def unique_names(values, name=lambda value: value):
    keys = [name(value).casefold() for value in values]
    if len(set(keys)) != len(keys):
        raise serializers.ValidationError("Enter each item only once.")
    return values


class MembershipBonusSerializer(serializers.Serializer):
    receipt_id = serializers.IntegerField()
    days = serializers.IntegerField()
    claimed = serializers.BooleanField()


class PaidPlanSerializer(serializers.Serializer):
    slug = serializers.CharField(allow_blank=True)
    name = serializers.CharField()
    country = serializers.CharField()
    days = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    currency = serializers.CharField(allow_blank=True)


class DraftSerializer(serializers.ModelSerializer):
    edit_status = serializers.SerializerMethodField()

    def get_edit_status(self, profile) -> str:
        if profile.moderation_status != Profile.Moderation.APPROVED:
            return ""
        return (profile.listing_edit or {}).get("status", "")

    generated_introduction = serializers.SerializerMethodField()
    city = serializers.PrimaryKeyRelatedField(
        queryset=City.objects.filter(
            models.Q(region__country__enabled=True)
            | models.Q(
                listed_in_directory=True, region__country__listed_in_directory=True
            )
        ),
        allow_null=True,
        required=False,
    )
    area = serializers.PrimaryKeyRelatedField(
        queryset=Area.objects.visible().filter(
            models.Q(city__region__country__enabled=True)
            | models.Q(
                city__listed_in_directory=True,
                city__region__country__listed_in_directory=True,
            )
        ),
        allow_null=True,
        required=False,
    )
    published = serializers.SerializerMethodField()
    active_membership = serializers.SerializerMethodField()
    publication_ready = serializers.SerializerMethodField()
    publication_blockers = serializers.SerializerMethodField()
    main_photo_status = serializers.CharField(read_only=True, allow_null=True)
    photos_pending_review = serializers.BooleanField(read_only=True)
    publication_payment_override = serializers.BooleanField(read_only=True)
    publication_override_ends_at = serializers.DateTimeField(read_only=True, allow_null=True)
    membership_ends_at = serializers.DateTimeField(read_only=True, allow_null=True)
    paid_plan = PaidPlanSerializer(read_only=True, allow_null=True)
    membership_bonus = MembershipBonusSerializer(read_only=True, allow_null=True)
    directory_tier = serializers.CharField(read_only=True)
    card_photo_id = serializers.UUIDField(read_only=True, allow_null=True)
    age = serializers.IntegerField(source="public_age", allow_null=True, read_only=True)
    photo_uploads_enabled = serializers.SerializerMethodField()
    video_uploads_enabled = serializers.SerializerMethodField()
    contact_phone = serializers.RegexField(
        r"^\+?[0-9][0-9 ()-]{5,22}[0-9]$", required=False, allow_blank=True
    )
    phone_country = serializers.RegexField(
        r"^[A-Z]{2}$", required=False, write_only=True
    )
    declared_age = serializers.IntegerField(
        min_value=18, max_value=120, allow_null=True, required=False
    )
    languages = SpokenLanguageSerializer(many=True, required=False, max_length=8)
    interests = serializers.ListField(
        child=serializers.CharField(max_length=45), max_length=12, required=False
    )
    availability = serializers.ListField(
        child=serializers.ChoiceField(
            choices=["weekdays", "weekends", "evenings", "flexible"]
        ),
        max_length=4,
        required=False,
    )
    additional_cities = serializers.PrimaryKeyRelatedField(
        queryset=City.objects.filter(listed_in_directory=True),
        many=True,
        required=False,
    )
    nearby_areas = serializers.PrimaryKeyRelatedField(
        queryset=Area.objects.visible().filter(city__listed_in_directory=True),
        many=True,
        required=False,
    )
    services = serializers.PrimaryKeyRelatedField(
        queryset=ListingService.objects.all(), many=True, required=False
    )
    meeting_preferences = serializers.ListField(
        child=serializers.ChoiceField(choices=MEETING_PREFERENCES),
        max_length=2,
        required=False,
    )

    class Meta:
        model = Profile
        fields = [
            "id",
            "slug",
            "display_name",
            "introduction",
            "generated_introduction",
            "edit_status",
            "gender",
            "contact_phone",
            "share_contact",
            "share_viber",
            "contact_email",
            "phone_country",
            "declared_age",
            "orientation",
            "ethnicity",
            "share_demographics",
            "nationality",
            "body_type",
            "bust_size",
            "share_appearance",
            "languages",
            "interests",
            "availability",
            "additional_cities",
            "nearby_areas",
            "services",
            "meeting_preferences",
            "show_age",
            "city",
            "area",
            "publication_consent",
            "publication_preferences_confirmed",
            "paused",
            "age_verified_at",
            "identity_verified_at",
            "moderation_status",
            "published",
            "active_membership",
            "publication_ready",
            "publication_blockers",
            "main_photo_status",
            "photos_pending_review",
            "publication_payment_override",
            "publication_override_ends_at",
            "membership_ends_at",
            "paid_plan",
            "membership_bonus",
            "directory_tier",
            "card_photo_id",
            "age",
            "photo_uploads_enabled",
            "video_uploads_enabled",
        ]
        read_only_fields = [
            "id",
            "age_verified_at",
            "identity_verified_at",
            "moderation_status",
            "publication_preferences_confirmed",
        ]

    def validate(self, attrs):
        if "services" in attrs:
            services = attrs["services"]
            if len(services) > 50 or len({service.pk for service in services}) != len(
                services
            ):
                raise serializers.ValidationError(
                    {"services": "Choose up to 50 distinct services."}
                )
            unavailable = {
                service.pk
                for service in services
                if not service.active
                and service.submitted_by_id != self.instance.owner_id
            }
            if unavailable and self.instance.services.filter(
                pk__in=unavailable
            ).count() != len(unavailable):
                raise serializers.ValidationError(
                    {"services": "One or more services are unavailable."}
                )
        city = attrs.get("city", self.instance.city)
        previous_city = self.instance.city
        if (
            "city" in attrs
            and city
            and ListingOnboarding.objects.filter(
                owner_id=self.instance.owner_id,
                kind=ListingOnboarding.Kind.INDIVIDUAL,
                country__isnull=False,
            )
            .exclude(country_id=city.region.country_id)
            .exists()
        ):
            raise serializers.ValidationError(
                {"city": "Choose a city in the country selected on the contact step."}
            )
        phone_country = attrs.pop("phone_country", None)
        country = city.region.country_id if city else phone_country
        phone = attrs.get("contact_phone", self.instance.contact_phone)
        known_country = bool(
            city
            or (
                phone
                and country
                and Country.objects.filter(
                    pk=country, listed_in_directory=True
                ).exists()
            )
        )
        if phone and "contact_phone" in attrs and not known_country:
            raise serializers.ValidationError(
                {"phone_country": "Select a WhatsApp country first."}
            )
        if (
            phone
            and known_country
            and (
                "contact_phone" in attrs
                or "city" in attrs
                or attrs.get("share_contact")
            )
        ):
            prefix = calling_code_for_country(country)
            normalized = normalize_whatsapp_number(phone, country)
            if not normalized:
                raise serializers.ValidationError(
                    {
                        "contact_phone": (
                            f"Enter a complete WhatsApp number for this country ({prefix})."
                            if prefix
                            else "Enter your WhatsApp number in international format, beginning with +."
                        )
                    }
                )
            if "contact_phone" in attrs:
                attrs["contact_phone"] = normalized
        if (
            "contact_phone" in attrs
            and attrs["contact_phone"] != self.instance.contact_phone
        ):
            attrs.setdefault("share_contact", False)
            attrs.setdefault("share_viber", False)
        if attrs.get("share_contact") and (not phone or not known_country):
            raise serializers.ValidationError(
                {
                    "share_contact": "Save a valid WhatsApp number and city before sharing it."
                }
            )
        if not attrs.get("share_contact", self.instance.share_contact):
            if attrs.get("share_viber"):
                raise serializers.ValidationError(
                    {"share_viber": "Share your public phone number before enabling Viber."}
                )
            if self.instance.share_viber:
                attrs["share_viber"] = False
        if "city" in attrs and city != previous_city:
            attrs.setdefault("area", None)
            attrs.setdefault("nearby_areas", [])
            if (
                not city
                or not previous_city
                or city.region.country_id != previous_city.region.country_id
            ):
                attrs.setdefault("additional_cities", [])
            elif "additional_cities" not in attrs:
                attrs["additional_cities"] = list(
                    self.instance.additional_cities.exclude(pk=city.pk)
                )
        area = attrs.get("area", self.instance.area)
        if area is not None and (city is None or area.city_id != city.pk):
            raise serializers.ValidationError(
                {"area": "Choose a neighbourhood in the selected town."}
            )
        if any(
            not city or item.city_id != city.pk or item.pk == getattr(area, "pk", None)
            for item in attrs.get("nearby_areas", ())
        ):
            raise serializers.ValidationError(
                {"nearby_areas": "Choose other areas within your primary city."}
            )
        if area and "area" in attrs and "nearby_areas" not in attrs:
            attrs["nearby_areas"] = list(self.instance.nearby_areas.exclude(pk=area.pk))
        if any(
            not city
            or item.pk == city.pk
            or item.region.country_id != city.region.country_id
            for item in attrs.get("additional_cities", ())
        ):
            raise serializers.ValidationError(
                {"additional_cities": "Choose other towns in the same country."}
            )
        for field, limit in (("additional_cities", 10), ("nearby_areas", 3)):
            places = attrs.get(field, ())
            if len(places) > limit or len({place.pk for place in places}) != len(
                places
            ):
                raise serializers.ValidationError(
                    {field: f"Choose up to {limit} distinct places."}
                )
        return attrs

    def validate_languages(self, value):
        return unique_names(value, lambda item: item["name"])

    def validate_interests(self, value):
        return unique_names(value)

    def validate_availability(self, value):
        return unique_names(value)

    def validate_meeting_preferences(self, value):
        unique_names(value)
        return [preference for preference in MEETING_PREFERENCES if preference in value]

    def get_generated_introduction(self, profile) -> str:
        return (
            render_introduction(profile, profile.active_service_names())
            if profile.introduction_template
            else ""
        )

    def get_published(self, profile) -> bool:
        return not profile.paused and self.get_publication_ready(profile)

    def get_publication_ready(self, profile) -> bool:
        return profile.ready_to_publish

    def get_publication_blockers(self, profile) -> list[str]:
        return list(profile.publication_blockers())

    def upload_policy(self):
        if not hasattr(self, "_upload_policy"):
            self._upload_policy = PlatformSettings.upload_policy()
        return self._upload_policy

    def get_photo_uploads_enabled(self, profile) -> bool:
        return self.upload_policy()["photo_uploads_enabled"]

    def get_video_uploads_enabled(self, profile) -> bool:
        return self.upload_policy()["video_uploads_enabled"]

    def get_active_membership(self, profile) -> bool:
        return profile.active_membership

    def to_representation(self, profile):
        data = super().to_representation(profile)
        blockers = profile.publication_blockers()
        for key in ("age", "identity"):
            if key in blockers:
                data[f"{key}_verified_at"] = None
        if data["edit_status"] == "pending":
            changes = profile.listing_edit["changes"]
            data.update(changes)
            if "introduction" in changes:
                data["generated_introduction"] = ""
        if not profile.active_membership:
            return data
        term, end, _ = membership_window(
            profile.owner_id, profile.city.region.country_id, timezone.now()
        )
        if term:
            data["membership_ends_at"] = self.fields["membership_ends_at"].to_representation(end)
            payment = getattr(term, "receipt", None)
            data["paid_plan"] = self.fields["paid_plan"].to_representation({
                "slug": term.plan.slug if term.plan else "",
                "name": term.plan.name if term.plan else "Membership",
                "country": term.country_id,
                "days": payment.term_days if payment else max(1, round((term.ends_at - term.starts_at).total_seconds() / 86_400)),
                "amount": payment.amount if payment else None,
                "currency": payment.currency if payment else "",
            })
            receipt = bonus_receipt(term)
            if receipt:
                data["membership_bonus"] = {
                    "receipt_id": receipt.pk,
                    "days": MembershipPlan.BONUS_DAYS,
                    "claimed": receipt.bonus_claimed_at is not None,
                }
        return data


class PublicProfileSerializer(serializers.ModelSerializer):
    introduction = serializers.SerializerMethodField()
    city = CitySerializer()
    area = serializers.SerializerMethodField()
    directory_tier = serializers.ChoiceField(
        choices=MembershipPlan.DirectoryTier.choices, allow_blank=True, read_only=True
    )
    badge_tier = serializers.ChoiceField(
        choices=MembershipPlan.DirectoryTier.choices, allow_blank=True, read_only=True
    )
    age = serializers.IntegerField(source="public_age", allow_null=True, read_only=True)
    card_photo_id = serializers.UUIDField(read_only=True, allow_null=True)
    has_video = serializers.BooleanField(read_only=True)
    is_new = serializers.SerializerMethodField()

    def get_is_new(self, profile) -> bool:
        return profile.created_at >= timezone.now() - timedelta(days=7)

    contact_phone = serializers.SerializerMethodField()

    def get_contact_phone(self, obj) -> str | None:
        return obj.public_phone

    def get_area(self, profile) -> dict | None:
        if profile.area and profile.area.publicly_visible:
            return AreaSerializer(profile.area).data
        return None

    def get_introduction(self, profile) -> str:
        return profile.introduction or self.get_generated_text(profile)

    def get_generated_text(self, profile):
        return (
            render_introduction(profile, profile.active_service_names())
            if profile.introduction_template
            else ""
        )

    class Meta:
        model = Profile
        fields = [
            "id",
            "slug",
            "display_name",
            "introduction",
            "gender",
            "directory_tier",
            "badge_tier",
            "age",
            "city",
            "area",
            "card_photo_id",
            "has_video",
            "is_new",
            "contact_phone",
        ]


class PublicProfileReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfileReview
        fields = ("id", "rating", "comment", "created_at")


class PublicProfileReviewsSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    average = serializers.FloatField(allow_null=True)
    recent = PublicProfileReviewSerializer(many=True)


class PublicProfileDetailSerializer(PublicProfileSerializer):
    reviews = serializers.SerializerMethodField()
    contact_email = serializers.EmailField(read_only=True)
    viber_phone = serializers.SerializerMethodField()
    languages = SpokenLanguageSerializer(many=True, read_only=True)
    interests = serializers.ListField(child=serializers.CharField(), read_only=True)
    availability = serializers.ListField(child=serializers.CharField(), read_only=True)
    orientation = serializers.SerializerMethodField()
    ethnicity = serializers.SerializerMethodField()
    nationality = serializers.SerializerMethodField()
    body_type = serializers.SerializerMethodField()
    bust_size = serializers.SerializerMethodField()
    additional_cities = serializers.SerializerMethodField()
    nearby_areas = serializers.SerializerMethodField()
    videos = serializers.SerializerMethodField()
    photos = serializers.SerializerMethodField()
    services = serializers.SerializerMethodField()
    meeting_preferences = serializers.ListField(
        child=serializers.ChoiceField(choices=MEETING_PREFERENCES), read_only=True
    )

    class Meta(PublicProfileSerializer.Meta):
        fields = [
            *PublicProfileSerializer.Meta.fields,
            "languages",
            "interests",
            "availability",
            "orientation",
            "ethnicity",
            "nationality",
            "body_type",
            "bust_size",
            "additional_cities",
            "nearby_areas",
            "videos",
            "photos",
            "contact_email",
            "viber_phone",
            "reviews",
            "services",
            "meeting_preferences",
        ]

    def get_services(self, obj) -> list[str]:
        return obj.active_service_names()

    @extend_schema_field(PublicProfileReviewsSerializer)
    def get_reviews(self, obj):
        reviews = obj.client_reviews.filter(status=ProfileReview.Status.APPROVED)
        totals = reviews.aggregate(count=models.Count("id"), average=models.Avg("rating"))
        return {
            **totals,
            "recent": list(reviews.values("id", "rating", "comment", "created_at")[:10]) if totals["count"] else [],
        }

    def get_viber_phone(self, obj) -> str | None:
        return self.get_contact_phone(obj) if obj.share_viber else None

    def get_orientation(self, obj) -> str:
        return obj.orientation if obj.share_demographics else ""

    def get_ethnicity(self, obj) -> str:
        return obj.ethnicity if obj.share_demographics else ""

    def get_nationality(self, obj) -> str:
        return obj.nationality if obj.share_appearance else ""

    def get_body_type(self, obj) -> str:
        return obj.body_type if obj.share_appearance else ""

    def get_bust_size(self, obj) -> str:
        return obj.bust_size if obj.share_appearance else ""

    def get_additional_cities(self, obj) -> list[str]:
        return list(
            obj.additional_cities.filter(
                listed_in_directory=True,
                region__country_id=obj.city.region.country_id,
            )
            .exclude(pk=obj.city_id)
            .values_list("name", flat=True)
        )

    def get_nearby_areas(self, obj) -> list[str]:
        return [
            area.name
            for area in obj.nearby_areas.all()
            if area.city_id == obj.city_id
            and area.pk != obj.area_id
            and area.publicly_visible
        ]

    def get_videos(self, obj) -> list[dict[str, str]]:
        return [
            {"id": str(pk), "title": title}
            for pk, title in ProfileVideo.published()
            .filter(profile=obj)
            .values_list("id", "title")
        ]

    def get_photos(self, obj) -> list[dict[str, str]]:
        return [
            {"id": str(pk), "kind": kind}
            for pk, kind in ProfilePhoto.published()
            .filter(profile=obj)
            .values_list("id", "kind")
        ]


class ReportSerializer(serializers.ModelSerializer):
    media_id = serializers.UUIDField(required=False)

    def create(self, validated_data):
        from apps.announcements.tasks import queue_report_alert

        report = super().create(validated_data)
        if report.needs_priority:
            queue_report_alert(report.pk)
        return report

    class Meta:
        model = ContentReport
        fields = ["reason", "details", "media_id"]


class DirectoryPagination(PageNumberPagination):
    page_size = 24


def owner_drafts():
    at = timezone.now()
    profiles = Profile.objects.available()
    paid_terms = Subscription.objects.filter(
        plan__audience="individual",
        owner_id=models.OuterRef("owner_id"),
        country_id=models.OuterRef("city__region__country_id"),
        status__in=[Subscription.Status.ACTIVE, Subscription.Status.EXPIRED],
        starts_at__lte=at,
    ).order_by("-ends_at")
    ready = profiles.published(at=at, include_paused=True).filter(
        pk=models.OuterRef("pk")
    )
    return (
        profiles.select_related("owner", "city__region__country", "area")
        .with_active_membership(at)
        .with_directory_tier(at)
        .with_card_photo(include_pending=True)
        .with_main_photo_review()
        .annotate(
            membership_ends_at=models.Subquery(paid_terms.values("ends_at")[:1]),
            ready_to_publish=models.Exists(ready),
            photos_pending_review=models.Exists(
                ProfilePhoto.objects.filter(
                    profile_id=models.OuterRef("pk"), status=ProfileVideo.Status.PENDING
                )
            ),
        )
    )


class ClaimMembershipBonusSerializer(serializers.Serializer):
    receipt_id = serializers.IntegerField(min_value=1)


@method_decorator(csrf_protect, name="dispatch")
class ClaimMembershipBonus(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ClaimMembershipBonusSerializer

    @extend_schema(responses=DraftSerializer)
    @transaction.atomic
    def post(self, request):
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        owner = get_object_or_404(User.objects.select_for_update(), pk=request.user.pk, is_active=True)
        profile = get_object_or_404(
            Profile.objects.available().select_related("city__region"),
            owner=owner,
            city__isnull=False,
        )
        at = timezone.now()
        term, _, queued = membership_window(owner.pk, profile.city.region.country_id, at, lock=True)
        receipt = bonus_receipt(term)
        if not receipt or receipt.pk != data.validated_data["receipt_id"]:
            return Response(
                {"detail": "There is no claimable bonus for this membership term."},
                status=status.HTTP_409_CONFLICT,
            )
        if receipt.bonus_claimed_at is None:
            extend_with_bonus(term, receipt, queued, at)
        return Response(DraftSerializer(owner_drafts().get(pk=profile.pk)).data)


def stage_approved_edit(profile, data, previous):
    # Keep the canonical row and its relations intact until staff review.
    changes = {}
    immediate = {}
    for field, value in data.validated_data.items():
        if field in {"paused", "publication_consent", "show_age", "declared_age"}:
            immediate[field] = value
            continue
        if field in {"share_contact", "share_viber", "share_demographics", "share_appearance"} and not value:
            immediate[field] = False
            continue
        if field == "contact_email" and not value:
            immediate[field] = ""
            continue
        if field in {"additional_cities", "nearby_areas", "services"}:
            if set(getattr(profile, field).values_list("pk", flat=True)) != {v.pk for v in value}:
                changes[field] = [str(v.pk) for v in value]
        elif getattr(profile, field) != value:
            changes[field] = str(value.pk) if isinstance(value, models.Model) else value
    if changes and changes != previous:
        immediate["listing_edit"] = {
            "status": "pending", "version": str(uuid4()), "changes": changes,
        }
    elif not changes and previous:
        immediate["listing_edit"] = None
    if {"publication_consent", "show_age", "paused"} & immediate.keys():
        immediate["publication_preferences_confirmed"] = True
    if immediate.get("listing_edit") and not profile.local_sample:
        from apps.announcements.tasks import queue_edit_alert

        queue_edit_alert(profile.pk, immediate["listing_edit"]["version"])
    if immediate:
        for key, value in immediate.items():
            setattr(profile, key, value)
        profile.save(update_fields=[*immediate, "updated_at"])


class ProfileDraft(generics.GenericAPIView):
    serializer_class = DraftSerializer

    @extend_schema(responses=DraftSerializer(allow_null=True))
    def get(self, request):
        profile = owner_drafts().filter(owner=request.user).first()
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
        def initial_name():
            return ListingOnboarding.objects.filter(
                owner=owner, kind=ListingOnboarding.Kind.INDIVIDUAL
            ).values_list("preferred_name", flat=True).first() or ""

        profile, _ = Profile.objects.select_for_update().get_or_create(
            owner=owner, defaults={"display_name": initial_name}
        )
        if profile.trashed_at:
            return Response(
                {"detail": "This profile is in Trash. Contact support to request a restore."},
                status=status.HTTP_409_CONFLICT,
            )
        approved = profile.moderation_status == Profile.Moderation.APPROVED
        previous = (profile.listing_edit or {}).get("changes", {}) if approved else {}
        payload = request.data
        if previous and hasattr(payload, "items"):
            payload = {**previous, **dict(payload.items())}
        data = self.get_serializer(profile, data=payload, partial=True)
        data.is_valid(raise_exception=True)
        template = profile.introduction_template
        if "introduction" in data.validated_data:
            template = (
                ""
                if data.validated_data["introduction"]
                else template or IntroductionTemplate.current_text()
            )
        reviewed_fields = {
            "display_name",
            "introduction",
            "city",
            "area",
            "gender",
            "orientation",
            "ethnicity",
            "share_demographics",
            "nationality",
            "body_type",
            "bust_size",
            "share_appearance",
            "languages",
            "interests",
            "availability",
            "meeting_preferences",
            "contact_phone",
            "share_contact",
            "share_viber",
            "contact_email",
        }
        if approved:
            stage_approved_edit(profile, data, previous)
            return Response(self.get_serializer(owner_drafts().get(pk=profile.pk)).data)

        content_changed = any(
            getattr(profile, field) != value
            for field, value in data.validated_data.items()
            if field in reviewed_fields
        )
        content_changed = content_changed or any(
            set(getattr(profile, field).values_list("pk", flat=True))
            != {place.pk for place in data.validated_data[field]}
            for field in ("additional_cities", "nearby_areas", "services")
            if field in data.validated_data
        )
        next_status = profile.moderation_status
        if (
            content_changed or template != profile.introduction_template
        ) and next_status in {
            Profile.Moderation.PENDING,
            Profile.Moderation.REJECTED,
        }:
            next_status = Profile.Moderation.DRAFT
        confirmed = profile.publication_preferences_confirmed or any(
            field in data.validated_data
            for field in ("publication_consent", "show_age", "paused")
        )
        alert = None
        if next_status == Profile.Moderation.DRAFT and profile.moderation_status == Profile.Moderation.PENDING:
            from apps.announcements.tasks import queue_edit_alert

            alert = {"status": "draft", "version": str(uuid4())}
            queue_edit_alert(profile.pk, alert["version"])
        elif next_status == Profile.Moderation.DRAFT and (profile.listing_edit or {}).get("status") == "draft":
            alert = profile.listing_edit
        data.save(
            moderation_status=next_status,
            listing_edit=alert,
            introduction_template=template,
            publication_preferences_confirmed=confirmed,
        )
        if "city" in data.validated_data:
            city = profile.city
            ListingOnboarding.objects.filter(
                owner=owner, kind=ListingOnboarding.Kind.INDIVIDUAL, rate__isnull=False
            ).exclude(rate__country_id=city.region.country_id if city else None).update(
                rate=None
            )
        return Response(self.get_serializer(owner_drafts().get(pk=profile.pk)).data)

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
        from .trash import move_profile_to_trash

        profile = Profile.objects.select_for_update().filter(owner=owner).first()
        if profile:
            move_profile_to_trash(profile)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileSubmit(generics.GenericAPIView):
    serializer_class = DraftSerializer

    @extend_schema(request=None, responses=DraftSerializer)
    @transaction.atomic
    def post(self, request):
        owner = get_object_or_404(
            User.objects.select_for_update(), pk=request.user.pk, is_active=True
        )
        profile = get_object_or_404(Profile.objects.available().select_for_update(of=("self",)), owner=owner)
        if profile.moderation_status in {
            Profile.Moderation.PENDING,
            Profile.Moderation.APPROVED,
        }:
            return Response(self.get_serializer(owner_drafts().get(pk=profile.pk)).data)
        if profile.moderation_status != Profile.Moderation.DRAFT:
            return Response(
                {
                    "detail": "This profile cannot be submitted in its current review state."
                },
                status=status.HTTP_409_CONFLICT,
            )
        if not owner.email_verified_at or not owner.adult_policy_acknowledged_at:
            raise serializers.ValidationError(
                {"detail": "Confirm your email and the adult policy before submitting."}
            )
        if not profile.display_name.strip() or not profile.city_id:
            raise serializers.ValidationError(
                {"detail": "Save a display name and town before submitting."}
            )
        if profile.services.exists() and not profile.meeting_preferences:
            raise serializers.ValidationError(
                {
                    "meeting_preferences": "Choose at least one meeting option before submitting."
                }
            )
        if not profile.city.region.country.enabled:
            raise serializers.ValidationError(
                {"detail": "Review submissions are unavailable in this market."}
            )
        profile.moderation_status = Profile.Moderation.PENDING
        profile.listing_edit = None
        if not profile.introduction and not profile.introduction_template:
            profile.introduction_template = IntroductionTemplate.current_text()
        profile.save(
            update_fields=["moderation_status", "listing_edit", "introduction_template", "updated_at"]
        )
        return Response(self.get_serializer(owner_drafts().get(pk=profile.pk)).data)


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


class CardPagination(DirectoryPagination):
    def paginate_queryset(self, queryset, request, view=None):
        # Sort narrow rows first. Never fetch media annotations and service lists
        # for thousands of discarded cards. Repeat eligibility on the final read.
        ids = super().paginate_queryset(queryset.values_list("pk", flat=True), request, view)
        if not ids:
            return ids
        cards = queryset.filter(pk__in=ids).order_by().in_bulk()
        return [cards[pk] for pk in ids if pk in cards]


def filter_directory(queryset, params):
    country = params.get("country")
    city = params.get("city")
    region = params.get("region")
    area = params.get("area")
    search = params.get("q")
    if country:
        queryset = queryset.filter(city__region__country_id=country.upper())
    if city:
        city_id = serializers.UUIDField().run_validation(city)
        alternate_city = Profile.additional_cities.through.objects.filter(
            profile_id=models.OuterRef("pk"),
            city_id=city_id,
            city__listed_in_directory=True,
            city__region__country_id=models.OuterRef("city__region__country_id"),
        )
        queryset = queryset.filter(
            models.Q(city_id=city_id) | models.Exists(alternate_city)
        )
    if region:
        region_id = serializers.IntegerField(
            min_value=1, max_value=2**63 - 1
        ).run_validation(region)
        queryset = queryset.filter(city__region_id=region_id)
    if area:
        area_id = serializers.UUIDField().run_validation(area)
        matching_areas = Area.objects.visible().filter(
            models.Q(pk=area_id) | models.Q(parent_id=area_id)
        )
        nearby_area = Profile.nearby_areas.through.objects.filter(
            area_id__in=matching_areas,
            profile_id=models.OuterRef("pk"),
            area__city_id=models.OuterRef("city_id"),
        )
        queryset = queryset.filter(
            models.Q(area_id__in=matching_areas) | models.Exists(nearby_area)
        )
    filters = DirectoryDemographics(data=params)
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
    return queryset


class ProfileList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicProfileSerializer
    pagination_class = CardPagination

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
            .with_public_card()
            .for_directory_cards()
            .order_by("id")
        )
        queryset = filter_directory(queryset, self.request.query_params)
        sort = self.request.query_params.get("sort")
        if sort == "recent":
            queryset = queryset.order_by("-created_at", "id")
        elif sort == "name":
            queryset = queryset.order_by("display_name", "id")
        return queryset


class FeaturedProfilePagination(CardPagination):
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
            .with_public_card()
            .for_directory_cards()
        )
        if tier is None:
            queryset = queryset.exclude(directory_tier="")
        elif tier != "all":
            tier = serializers.ChoiceField(
                choices=MembershipPlan.DirectoryTier
            ).run_validation(tier)
            queryset = queryset.filter(directory_tier=tier)
        queryset = filter_directory(queryset, params)
        if params.get("sort") == "name":
            return queryset.order_by("display_name", "id")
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
    serializer_class = PublicProfileDetailSerializer

    def get_queryset(self):
        return (
            Profile.objects.published()
            .with_directory_tier()
            .with_public_card()
            .select_related("city__region__country", "area__parent")
            .with_public_services()
        )


class ProfileDetailBySlug(ProfileDetail):
    lookup_field = "slug"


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
        media = report.validated_data.get("media_id")
        if media and not any(model.published().filter(pk=media, profile=profile).exists()
                             for model in (ProfilePhoto, ProfileVideo)):
            raise Http404
        report.save(profile=profile, scope="media" if media else "profile")
        return Response(status=status.HTTP_201_CREATED)


class ReviewSubmissionSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(max_length=1000)
    met_in_person = serializers.BooleanField()

    def validate_met_in_person(self, value):
        if not value:
            raise serializers.ValidationError("Confirm that you met in person.")
        return value


@method_decorator(csrf_protect, name="dispatch")
class SubmitProfileReview(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = ReviewSubmissionSerializer
    throttle_scope = "profile_review"

    @extend_schema(responses={201: None})
    def post(self, request, pk):
        profile = get_object_or_404(Profile.objects.published(), pk=pk)
        if request.user.pk == profile.owner_id:
            return Response({"detail": "You cannot review your own listing."}, status=status.HTTP_403_FORBIDDEN)
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        _, created = ProfileReview.objects.get_or_create(
            profile=profile,
            author=None,
            rating=data.validated_data["rating"],
            comment=data.validated_data["comment"],
        )
        if not created:
            return Response({"detail": "This review has already been submitted."}, status=status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_201_CREATED)
