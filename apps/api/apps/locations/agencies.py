from datetime import timedelta

from django.conf import settings
from django.db.models import Prefetch, Q, prefetch_related_objects
from django.utils import timezone
from rest_framework import filters, generics, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.profiles.models import Profile
from apps.profiles.scanning import cleared
from apps.profiles.views import PublicProfileSerializer

from .agency_workflows import agency_phone, roster_limit
from .models import AgencyPhoto, AgencyRosterMedia, MassageAgency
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
        phone = agency_phone(agency)
        return {"phone": phone, "calls": agency.show_calls, "whatsapp": agency.show_whatsapp} if phone else None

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
                agency.roster.filter(status="active").select_related("verification").order_by("pk")[:roster_limit(agency)]
            )
            self._phone = agency_phone(agency) if any(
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
        rows = PublicProfileSerializer(queryset[:4] if preview else queryset, many=True).data
        fields = ("id", "display_name", "gender", "card_photo_id")
        return [{key: row[key] for key in fields if key in row} for row in rows]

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


class FeaturedAgencies(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicAgencyRosterSerializer

    def get(self, request):
        agencies = (
            public_agencies()
            .filter(Q(roster__status="active") | Q(gallery__cover=True, gallery__status="approved"))
            .distinct()
            .select_related("city__region", "area__parent")
        )
        featured = []
        for agency in agencies[:12]:
            data = self.get_serializer(agency, context={"preview": True}).data
            if data["roster_count"] or data["cover"]:
                featured.append(data)
            if len(featured) == 3:
                break
        return Response(featured)


def current_checks(entry):
    record = getattr(entry, "verification", None)
    if record is None:
        return False
    now = timezone.now()
    return record.revision == entry.revision and now - timedelta(days=settings.VERIFICATION_VALID_DAYS) < record.checked_at <= now
