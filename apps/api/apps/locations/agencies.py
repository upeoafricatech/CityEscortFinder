from datetime import timedelta

from django.conf import settings
from django.db.models import OuterRef, Prefetch, Subquery, prefetch_related_objects
from django.utils import timezone
from rest_framework import filters, generics, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.models import ListingOnboarding
from apps.profiles.models import ContentReport, Profile, ProfileVideo
from apps.profiles.scanning import cleared
from apps.profiles.views import PublicProfileSerializer
from apps.subscriptions.models import MembershipPlan, Subscription

from .agency_workflows import agency_phone, roster_limit
from .contact import normalize_whatsapp_number
from .models import (
    AgencyCapacityRequest,
    AgencyPhoto,
    AgencyRosterEntry,
    AgencyRosterMedia,
    MassageAgency,
)
from .views import CitySerializer


class AgencyPagination(PageNumberPagination):
    page_size = 24


class MassageAgencySerializer(serializers.ModelSerializer):
    city = CitySerializer()
    cover = serializers.SerializerMethodField()

    def get_cover(self, agency) -> dict | None:
        return next(({"id": item.pk, "illustrated": item.illustrated}
                     for item in agency.visible_gallery if item.cover), None)

    class Meta:
        model = MassageAgency
        fields = ["id", "name", "description", "website", "city", "cover"]


class PublicAgencyRosterSerializer(MassageAgencySerializer):
    gallery = serializers.SerializerMethodField()
    contact = serializers.SerializerMethodField()

    def get_gallery(self, agency) -> list[dict]:
        if self.context.get("preview"):
            return []
        return [{"id": item.pk, "illustrated": item.illustrated} for item in agency.visible_gallery]

    def get_contact(self, agency) -> dict | None:
        if not (agency.show_calls or agency.show_whatsapp) or (self.context.get("preview") and not agency.show_calls):
            return None
        phone = self.phone(agency)
        return {"phone": phone, "calls": agency.show_calls, "whatsapp": agency.show_whatsapp} if phone else None

    @staticmethod
    def phone(agency):
        return agency_phone(agency)

    roster = serializers.SerializerMethodField()
    roster_count = serializers.SerializerMethodField()
    managed_roster = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()

    class Meta(MassageAgencySerializer.Meta):
        fields = [
            *MassageAgencySerializer.Meta.fields,
            "location",
            "roster",
            "roster_count",
            "managed_roster", "contact", "opening_hours", "amenities", "gallery",
        ]

    def places(self, agency):
        if getattr(self, "_places_agency", None) != agency.pk:
            self._places_agency = agency.pk
            self._places = list(
                agency.roster.filter(status="active").exclude(
                    pk__in=ContentReport.held_ids("person_id"),
                ).select_related("verification").order_by("pk")[:roster_limit(agency)]
            )
            self._phone = self.phone(agency) if any(
                entry.contact_source == "agency" for entry in self._places
            ) else None
        return self._places

    def managed(self, agency):
        return [
            entry for entry in self.places(agency)
            if entry.profile_id is None and entry.permission_at and entry.age_verified
            and entry.identity_verified and entry.consent_verified and current_checks(entry)
            and (entry.contact_source == "personal" or entry.contact_phone == self._phone)
        ]

    def get_managed_roster(self, agency) -> list[dict]:
        entries = self.managed(agency)
        preview = self.context.get("preview")
        if preview:
            entries = entries[:4]
        media = cleared(AgencyRosterMedia.objects.all()).filter(status="approved").only("id", "kind", "entry_id")
        if preview:
            media = media.filter(kind="main")
        else:
            prefetch_related_objects(entries, "services")
        prefetch_related_objects(entries, Prefetch("media", queryset=media, to_attr="visible_files"))
        result = []
        for entry in entries:
            row = {
                "id": entry.pk, "display_name": entry.display_name,
                "main_photo": next((item.pk for item in entry.visible_files if item.kind == "main"), None),
            }
            if not preview:
                details = entry.details
                row.update(
                    introduction=entry.introduction,
                    details={key: details[key] for key in ("gender", "languages", "interests", "availability",
                             "meeting_preferences") if key in details},
                    age=details.get("declared_age") if details.get("show_age") else None,
                    services=[service.name for service in entry.services.all() if service.active],
                    photos=[item.pk for item in entry.visible_files if item.kind == "portfolio"],
                    videos=[item.pk for item in entry.visible_files if item.kind == "video"],
                )
            result.append(row)
        return result

    def public_roster(self, agency):
        reserved = [entry.profile_id for entry in self.places(agency) if entry.profile_id]
        return (
            Profile.objects.published()
            .filter(
                pk__in=reserved, city__region__country_id=agency.city.region.country_id
            )
            .with_directory_tier()
            .with_public_card()
            .with_public_services()
            .select_related("city__region__country", "area__parent")
            .order_by("display_name", "pk")
        )

    def get_roster(self, agency) -> list[dict]:
        queryset = self.public_roster(agency)
        preview = self.context.get("preview")
        if not preview:
            queryset = queryset.prefetch_related(Prefetch(
                "videos", queryset=ProfileVideo.published().only("id", "profile_id"), to_attr="public_clips",
            ))
        profiles = list(queryset[:4] if preview else queryset)
        rows = PublicProfileSerializer(profiles, many=True).data
        fields = ("id", "display_name", "gender", "card_photo_id")
        result = [{key: row[key] for key in fields if key in row} for row in rows]
        if not preview:
            for row, profile in zip(result, profiles, strict=True):
                row["videos"] = [clip.pk for clip in profile.public_clips]
        return result

    def get_roster_count(self, agency) -> int:
        return self.public_roster(agency).count() + len(self.managed(agency))

    def get_location(self, agency) -> str:
        if (
            agency.area
            and agency.area.city_id == agency.city_id
            and agency.area.publicly_visible
        ):
            return agency.area.name
        return ""


def public_agencies():
    return MassageAgency.published().prefetch_related(Prefetch(
        "gallery", queryset=cleared(AgencyPhoto.objects.all()).filter(status="approved").defer("data"),
        to_attr="visible_gallery",
    ))


class MassageAgencyList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = MassageAgencySerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["name", "city__name"]
    pagination_class = AgencyPagination

    def get_serializer_class(self):
        if self.request.query_params.get("cards") == "1":
            return PublicAgencyRosterSerializer
        return super().get_serializer_class()

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "preview": True}

    def get_queryset(self):
        return public_agencies().select_related("city__region", "area__parent")


class MassageAgencyDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicAgencyRosterSerializer

    def get_queryset(self):
        return public_agencies().select_related("city__region", "area__parent")


class FeaturedAgencySerializer(PublicAgencyRosterSerializer):
    """Use only the batched public card data, never fetch a full profile per slide."""

    @staticmethod
    def phone(agency):
        return normalize_whatsapp_number(agency.card_phone, agency.city.region.country_id) if agency.card_phone else None

    def places(self, agency):
        self._phone = self.phone(agency)
        return agency.active_entries[:agency.paid_limit or agency.BASE_ROSTER_LIMIT]

    def public_roster(self, agency):
        return [
            entry.public_member for entry in self.places(agency)
            if entry.public_member and entry.public_member.city.region.country_id == agency.city.region.country_id
        ]

    def get_roster(self, agency) -> list[dict]:
        profiles = sorted(self.public_roster(agency), key=lambda p: (p.display_name, p.pk))
        return [
            {"id": p.pk, "display_name": p.display_name, "gender": p.gender, "card_photo_id": p.card_photo_id}
            for p in profiles[:4]
        ]

    def get_roster_count(self, agency) -> int:
        return len(self.public_roster(agency)) + len(self.managed(agency))


class FeaturedAgencies(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = FeaturedAgencySerializer

    def get(self, request):
        now = timezone.now()
        phone = ListingOnboarding.objects.filter(
            owner_id=OuterRef("owner_id"), kind=ListingOnboarding.Kind.ORGANISATION,
            agency_city__region__country_id=OuterRef("city__region__country_id"),
        )
        limits = AgencyCapacityRequest.objects.filter(
            agency_id=OuterRef("pk"), status=AgencyCapacityRequest.Status.PAID,
            term__owner_id=OuterRef("owner_id"), term__country_id=OuterRef("city__region__country_id"),
            term__plan__audience=MembershipPlan.Audience.ORGANISATION,
            term__status=Subscription.Status.ACTIVE, term__starts_at__lte=now, term__ends_at__gt=now,
        ).order_by("-requested_limit")
        members = Profile.objects.published().with_card_photo().select_related("city__region").only(
            "id", "display_name", "gender", "city__region__country_id",
        )
        portraits = cleared(AgencyRosterMedia.objects.all()).filter(
            kind="main", status="approved",
        ).only("id", "kind", "entry_id")
        entries = AgencyRosterEntry.objects.filter(status="active").exclude(
            pk__in=ContentReport.held_ids("person_id"),
        ).select_related(
            "verification",
        ).order_by("pk").prefetch_related(
            Prefetch("profile", queryset=members, to_attr="public_member"),
            Prefetch("media", queryset=portraits, to_attr="visible_files"),
        )
        agencies = public_agencies().select_related("city__region", "area__parent").annotate(
            card_phone=Subquery(phone.values("agency_contact_phone")[:1]),
            paid_limit=Subquery(limits.values("requested_limit")[:1]),
        ).prefetch_related(Prefetch("roster", queryset=entries, to_attr="active_entries"))
        return Response(self.get_serializer(agencies, many=True, context={"preview": True}).data)


def current_checks(entry):
    record = getattr(entry, "verification", None)
    if record is None:
        return False
    now = timezone.now()
    return record.revision == entry.revision and now - timedelta(days=settings.VERIFICATION_VALID_DAYS) < record.checked_at <= now
