from django.conf import settings
from django.core.validators import URLValidator
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.functional import cached_property
from rest_framework import generics, serializers
from rest_framework.response import Response

from apps.locations.agency_workflows import (
    active_terms,
    change_capacity,
    change_draft_capacity,
    reserved_slots,
    roster_limit,
)
from apps.locations.agency_workspace import CapacitySerializer
from apps.locations.contact import normalize_whatsapp_number
from apps.locations.models import Area, City, Country, MassageAgency
from apps.profiles.models import Profile
from apps.subscriptions.models import MembershipRate

from .models import ListingOnboarding, User


class PlanChoice(serializers.Serializer):
    plan = serializers.SlugField(max_length=50)
    country = serializers.RegexField(r"^[A-Z]{2}$")
    days = serializers.IntegerField(min_value=1, max_value=32767)


class PricingRequest(serializers.Serializer):
    action = serializers.ChoiceField(choices=["request", "close"])
    requested_limit = serializers.IntegerField(min_value=11, max_value=32767, required=False)
    request_id = serializers.IntegerField(min_value=1, required=False)

    def validate(self, attrs):
        key = "requested_limit" if attrs.get("action") == "request" else "request_id"
        if "action" not in attrs or key not in attrs:
            raise serializers.ValidationError("Specify a roster size or a request to close.")
        return attrs


class OnboardingSerializer(serializers.ModelSerializer):
    capacity_action = PricingRequest(write_only=True, required=False)
    capacity = serializers.SerializerMethodField()
    submit_agency = serializers.BooleanField(write_only=True, required=False)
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
        queryset=Area.objects.visible().filter(city__listed_in_directory=True),
        allow_null=True,
        required=False,
    )
    step = serializers.IntegerField(min_value=0, max_value=6, required=False)
    selection = PlanChoice(allow_null=True, required=False, write_only=True)
    selected_plan = serializers.SerializerMethodField()
    agency_listing = serializers.SerializerMethodField()
    listing_kind_locked = serializers.SerializerMethodField()

    class Meta:
        model = ListingOnboarding
        fields = (
            "kind",
            "listing_kind_locked",
            "preferred_name",
            "step",
            "country",
            "agency_contact_phone",
            "agency_name",
            "agency_description",
            "agency_website",
            "agency_city",
            "agency_area",
            "agency_consent",
            "agency_listing",
            "selection",
            "selected_plan",
            "submit_agency",
            "capacity_action",
            "capacity",
        )

    @cached_property
    def agency(self):
        return MassageAgency.objects.filter(owner_id=self.instance.owner_id).first()

    @cached_property
    def individual(self):
        return (
            Profile.objects.filter(owner_id=self.instance.owner_id)
            .select_related("city__region")
            .first()
        )

    @cached_property
    def locked_kind(self):
        profile = self.individual
        established = profile and (
            profile.moderation_status != Profile.Moderation.DRAFT
            or (
                profile.publication_preferences_confirmed
                and profile.city_id
                and profile.display_name
            )
        )
        if self.agency and (
            self.instance.kind == ListingOnboarding.Kind.ORGANISATION or not established
        ):
            return ListingOnboarding.Kind.ORGANISATION
        if established:
            return ListingOnboarding.Kind.INDIVIDUAL
        return None

    def get_listing_kind_locked(self, draft) -> bool:
        return self.locked_kind is not None

    def get_agency_listing(self, draft) -> dict | None:
        if draft.kind != ListingOnboarding.Kind.ORGANISATION:
            return None
        agency = self.agency
        if not agency:
            return None
        if MassageAgency.published().filter(pk=agency.pk).exists():
            status = "live"
        elif not agency.publication_consent:
            status = "consent_needed"
        else:
            status = "approved" if agency.approved else "pending"
        now = timezone.now()
        term = active_terms(agency, now).select_related("plan", "receipt").order_by("-ends_at", "-pk").first()
        listing = {"id": agency.pk, "status": status, "membership_end": None}
        if term:
            receipt = getattr(term, "receipt", None)
            listing.update(
                membership_end=term.ends_at.isoformat(),
                limit=roster_limit(agency, now),
                used=reserved_slots(agency),
                paid_plan={
                    "slug": term.plan.slug, "name": term.plan.name, "country": term.country_id,
                    "days": receipt.term_days if receipt else max(1, (term.ends_at - term.starts_at).days),
                    "amount": str(receipt.amount) if receipt else None, "currency": term.country.currency,
                },
            )
        return listing

    def get_capacity(self, draft) -> dict | None:
        if draft.kind != ListingOnboarding.Kind.ORGANISATION or not draft.pk:
            return None
        source = self.agency or draft
        latest = source.capacity_requests.select_related("term").first()
        return CapacitySerializer(latest).data if latest else None

    def get_selected_plan(self, draft) -> dict | None:
        rate = draft.rate
        if not rate or rate.archived or rate.plan.archived:
            return None
        return {
            "plan": rate.plan.slug,
            "country": rate.country_id,
            "days": rate.duration_days,
        }

    def validate(self, attrs):
        kind = attrs.get("kind", self.instance.kind)
        if self.locked_kind and kind != self.locked_kind:
            raise serializers.ValidationError(
                {"kind": "This account already has a listing of a different type."}
            )
        agency = kind == ListingOnboarding.Kind.ORGANISATION
        city = (
            attrs.get("agency_city", self.instance.agency_city)
            if agency
            else (self.individual.city if self.individual else None)
        )
        country = city.region.country_id if city else None
        contact_changed = "country" in attrs or "agency_contact_phone" in attrs
        if kind != self.instance.kind and "country" not in attrs:
            attrs["country"] = city.region.country if city else None
        locked = attrs.get("country", self.instance.country)
        if agency:
            area = attrs.get("agency_area", self.instance.agency_area)
            if area and (not city or area.city_id != city.pk):
                raise serializers.ValidationError(
                    {"agency_area": "Choose a location within the selected city."}
                )
            phone = attrs.get(
                "agency_contact_phone", self.instance.agency_contact_phone
            )
            if phone and contact_changed:
                contact_country = (
                    locked.pk if locked else city.region.country_id if city else ""
                )
                normalized = (
                    normalize_whatsapp_number(phone, contact_country)
                    if contact_country
                    else None
                )
                if not normalized:
                    raise serializers.ValidationError(
                        {
                            "agency_contact_phone": "Enter a WhatsApp number with the selected country's calling code."
                        }
                    )
                attrs["agency_contact_phone"] = normalized
        if locked and country and locked.pk != country:
            raise serializers.ValidationError(
                {
                    "country": "Choose a city in the country selected on the contact step."
                }
            )
        capacity = attrs.get("capacity_action")
        if capacity:
            if (not agency or kind != self.instance.kind or not city
                    or not self.instance.agency_name.strip()
                    or set(attrs) - {"capacity_action", "selection", "step"}
                    or attrs.get("step", 5) != 5):
                raise serializers.ValidationError(
                    {"capacity_action": "Save your agency details before requesting a quote."}
                )
            if capacity["action"] == "request" and not attrs.get("selection"):
                raise serializers.ValidationError({"selection": "Select an agency plan first."})
            if capacity["action"] == "close" and "selection" in attrs:
                raise serializers.ValidationError("Close the request separately.")
            attrs["step"] = 5
        choice = attrs.pop("selection", serializers.empty)
        if agency and attrs.get("submit_agency") and choice is serializers.empty:
            # Recheck a saved selection against today's catalog before review.
            choice = self.get_selected_plan(self.instance)
        if agency and attrs.get("submit_agency") and choice is None:
            raise serializers.ValidationError(
                {"selection": "Choose an agency plan before submitting for review."}
            )
        if choice is serializers.empty:
            rate = self.instance.rate
            if rate and (
                rate.country_id != country
                or rate.plan.audience != kind
                or rate.archived or rate.plan.archived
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
        candidates = MembershipRate.catalog_rates().filter(country__listed_in_directory=True)
        published = candidates.filter(
            published=True, plan__published=True, country__enabled=True
        )
        available = (
            candidates if settings.DEBUG and settings.PRICING_PREVIEW and not published.exists() else published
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
        if Profile.objects.filter(owner=owner, trashed_at__isnull=False).exists():
            raise serializers.ValidationError({"detail": "This profile is in Trash. Contact support to request a restore."})
        draft, _ = ListingOnboarding.objects.select_for_update().get_or_create(owner=owner)
        serializer = self.get_serializer(draft, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        submit_agency = serializer.validated_data.pop("submit_agency", False)
        capacity = serializer.validated_data.pop("capacity_action", None)
        previous_rate = draft.rate_id
        changed = {
            key
            for key, value in serializer.validated_data.items()
            if key
            in {
                "kind",
                "agency_consent",
                "agency_name",
                "agency_contact_phone",
                "agency_description",
                "agency_website",
                "agency_city",
                "agency_area",
            }
            and getattr(draft, key) != value
        }
        draft = serializer.save()
        if "kind" in changed or previous_rate != draft.rate_id:
            draft.capacity_requests.filter(status__in=["requested", "quoted"]).update(status="closed")
        if capacity:
            if serializer.agency:
                change_capacity(serializer.agency.pk, capacity["action"], capacity)
            else:
                change_draft_capacity(draft, capacity["action"], capacity)
        if changed or submit_agency:
            self.sync_agency(draft, submit_agency, changed)
        return Response(self.get_serializer(draft).data)

    def sync_agency(self, draft, submit, changed):
        agency = (
            MassageAgency.objects.select_for_update().filter(owner=draft.owner).first()
        )
        if submit and (
            draft.kind != ListingOnboarding.Kind.ORGANISATION
            or not draft.owner.email_verified_at
            or not draft.owner.adult_policy_acknowledged_at
            or not draft.agency_consent
            or not draft.agency_city_id
            or not draft.agency_name.strip()
            or not draft.agency_contact_phone
        ):
            raise serializers.ValidationError(
                {
                    "submit_agency": "Complete the agency details and confirm your email and publication consent before submitting."
                }
            )
        if not agency and not submit:
            return
        if (
            draft.kind != ListingOnboarding.Kind.ORGANISATION
            or not draft.agency_city_id
            or not draft.agency_name.strip()
        ):
            if agency and (agency.approved or agency.publication_consent):
                agency.approved = agency.publication_consent = False
                agency.save(update_fields=["approved", "publication_consent"])
            return
        fields = {
            "agency_name": "name",
            "agency_description": "description",
            "agency_website": "website",
            "agency_city_id": "city_id",
            "agency_area_id": "area_id",
        }
        content = {
            target: getattr(draft, source)
            for source, target in fields.items()
            if submit or source.removesuffix("_id") in changed
        }
        if (
            MassageAgency.objects.filter(
                city_id=content.get("city_id", agency.city_id if agency else None),
                name=content.get("name", agency.name if agency else ""),
            )
            .exclude(owner=draft.owner)
            .exists()
        ):
            raise serializers.ValidationError(
                {
                    "agency_name": "An agency already uses this name in the selected city."
                }
            )
        if agency is None:
            agency = MassageAgency.objects.create(
                owner=draft.owner, publication_consent=True, **content
            )
            draft.capacity_requests.filter(status__in=["requested", "quoted"]).update(
                draft=None, agency=agency
            )
            return
        if "agency_contact_phone" in changed or "agency_city" in changed:
            from django.db.models import F

            agency.show_calls = agency.show_whatsapp = False
            entries = agency.roster.filter(profile__isnull=True).exclude(status="removed")
            if "agency_city" not in changed:
                entries = entries.filter(contact_source="agency")
            entries.update(status="review", consent_verified=False, revision=F("revision") + 1)
        consent = (
            draft.agency_consent
            if submit or "agency_consent" in changed
            else agency.publication_consent
        )
        if (
            any(getattr(agency, field) != value for field, value in content.items())
            or not consent
        ):
            agency.approved = False
        for field, value in content.items():
            setattr(agency, field, value)
        agency.publication_consent = consent
        agency.save()
