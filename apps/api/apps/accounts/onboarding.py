from django.conf import settings
from django.core.validators import URLValidator
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.response import Response

from apps.locations.models import Area, City, Country
from apps.profiles.models import Profile
from apps.subscriptions.models import MembershipRate

from .models import ListingOnboarding, User


class PlanChoice(serializers.Serializer):
    plan = serializers.SlugField(max_length=50)
    country = serializers.RegexField(r"^[A-Z]{2}$")
    days = serializers.IntegerField(min_value=1, max_value=32767)


class OnboardingSerializer(serializers.ModelSerializer):
    country = serializers.PrimaryKeyRelatedField(
        queryset=Country.objects.filter(listed_in_directory=True),
        allow_null=True,
        required=False,
    )
    agency_city = serializers.PrimaryKeyRelatedField(
        queryset=City.objects.filter(
            listed_in_directory=True, region__country__listed_in_directory=True
        ),
        allow_null=True,
        required=False,
    )
    agency_website = serializers.URLField(
        allow_blank=True, required=False, validators=[URLValidator(schemes=["https"])]
    )
    agency_area = serializers.PrimaryKeyRelatedField(
        queryset=Area.objects.filter(city__listed_in_directory=True),
        allow_null=True,
        required=False,
    )
    step = serializers.IntegerField(min_value=0, max_value=6, required=False)
    selection = PlanChoice(allow_null=True, required=False, write_only=True)
    selected_plan = serializers.SerializerMethodField()

    class Meta:
        model = ListingOnboarding
        fields = (
            "kind",
            "step",
            "country",
            "agency_contact_phone",
            "agency_name",
            "agency_description",
            "agency_website",
            "agency_city",
            "agency_area",
            "agency_consent",
            "selection",
            "selected_plan",
        )

    def get_selected_plan(self, draft) -> dict | None:
        rate = draft.rate
        if not rate or rate.plan.archived:
            return None
        return {
            "plan": rate.plan.slug,
            "country": rate.country_id,
            "days": rate.duration_days,
        }

    def validate(self, attrs):
        kind = attrs.get("kind", self.instance.kind)
        city = attrs.get("agency_city", self.instance.agency_city)
        locked = attrs.get("country", self.instance.country)
        if kind == ListingOnboarding.Kind.ORGANISATION:
            area = attrs.get("agency_area", self.instance.agency_area)
            if area and (not city or area.city_id != city.pk):
                raise serializers.ValidationError(
                    {"agency_area": "Choose a location within the selected city."}
                )
            phone = attrs.get(
                "agency_contact_phone", self.instance.agency_contact_phone
            )
            if phone and ("country" in attrs or "agency_contact_phone" in attrs):
                codes = {"KE": "+254", "TZ": "+255", "UG": "+256", "ZA": "+27"}
                prefix = codes.get(
                    locked.pk if locked else (city.region.country_id if city else "")
                )
                normalized = phone.translate(str.maketrans("", "", " ()-"))
                suffix = normalized.removeprefix(prefix) if prefix else ""
                if (
                    not prefix
                    or not normalized.startswith(prefix)
                    or len(suffix) != 9
                    or not suffix.isascii()
                    or not suffix.isdigit()
                    or suffix.startswith("0")
                ):
                    raise serializers.ValidationError(
                        {
                            "agency_contact_phone": "Enter a WhatsApp number with the selected country's calling code."
                        }
                    )
                attrs["agency_contact_phone"] = normalized
        if kind == ListingOnboarding.Kind.INDIVIDUAL:
            profile = (
                Profile.objects.filter(owner=self.instance.owner)
                .select_related("city__region")
                .first()
            )
            city = profile.city if profile else None
        country = city.region.country_id if city else None
        if locked and country and locked.pk != country:
            raise serializers.ValidationError(
                {
                    "country": "Choose a city in the country selected on the contact step."
                }
            )
        choice = attrs.pop("selection", serializers.empty)
        if choice is serializers.empty:
            rate = self.instance.rate
            if rate and (
                rate.country_id != country
                or rate.plan.audience != kind
                or rate.plan.archived
            ):
                attrs["rate"] = None
            return attrs
        attrs["rate"] = None
        if choice is None:
            return attrs
        if not country or choice["country"] != country:
            raise serializers.ValidationError(
                {"selection": "Choose a plan for your listing’s country."}
            )
        candidates = MembershipRate.objects.filter(
            plan__archived=False, country__listed_in_directory=True
        )
        published = candidates.filter(
            published=True, plan__published=True, country__enabled=True
        )
        available = (
            candidates if settings.DEBUG and not published.exists() else published
        )
        rate = available.filter(
            plan__slug=choice["plan"],
            plan__audience=kind,
            country_id=country,
            duration_days=choice["days"],
        ).first()
        if rate is None:
            raise serializers.ValidationError(
                {"selection": "This plan is no longer available."}
            )
        attrs["rate"] = rate
        return attrs


class OnboardingDetail(generics.GenericAPIView):
    serializer_class = OnboardingSerializer

    def get(self, request):
        draft = ListingOnboarding.objects.filter(owner=request.user).first()
        return Response(
            self.get_serializer(draft or ListingOnboarding(owner=request.user)).data
        )

    @transaction.atomic
    def put(self, request):
        owner = get_object_or_404(
            User.objects.select_for_update(), pk=request.user.pk, is_active=True
        )
        draft, _ = ListingOnboarding.objects.get_or_create(owner=owner)
        serializer = self.get_serializer(draft, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
