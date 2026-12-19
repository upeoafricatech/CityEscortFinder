from rest_framework import filters, generics, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.profiles.models import Profile
from apps.profiles.views import PublicProfileSerializer

from .agency_workflows import roster_limit
from .models import MassageAgency
from .views import CitySerializer


class AgencyPagination(PageNumberPagination):
    page_size = 24


class MassageAgencySerializer(serializers.ModelSerializer):
    city = CitySerializer()

    class Meta:
        model = MassageAgency
        fields = ["id", "name", "description", "website", "city"]


class PublicAgencyRosterSerializer(MassageAgencySerializer):
    roster = serializers.SerializerMethodField()
    roster_count = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()

    class Meta(MassageAgencySerializer.Meta):
        fields = [
            *MassageAgencySerializer.Meta.fields,
            "location",
            "roster",
            "roster_count",
        ]

    def public_roster(self, agency):
        reserved = (
            agency.roster.filter(status="active")
            .order_by("pk")
            .values("profile_id")[: roster_limit(agency)]
        )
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
        return PublicProfileSerializer(
            queryset[:4] if preview else queryset, many=True
        ).data

    def get_roster_count(self, agency) -> int:
        return self.public_roster(agency).count()

    def get_location(self, agency) -> str:
        if (
            agency.area
            and agency.area.city_id == agency.city_id
            and agency.area.publicly_visible
        ):
            return agency.area.name
        return ""


class MassageAgencyList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = MassageAgencySerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["name", "city__name"]
    pagination_class = AgencyPagination

    def get_queryset(self):
        return MassageAgency.published().select_related("city__region")


class MassageAgencyDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicAgencyRosterSerializer

    def get_queryset(self):
        return MassageAgency.published().select_related("city__region", "area__parent")


class FeaturedAgencies(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicAgencyRosterSerializer

    def get(self, request):
        agencies = (
            MassageAgency.published()
            .filter(roster__status="active")
            .distinct()
            .select_related("city__region", "area__parent")
        )
        featured = []
        for agency in agencies[:12]:
            data = self.get_serializer(agency, context={"preview": True}).data
            if data["roster"]:
                featured.append(data)
            if len(featured) == 3:
                break
        return Response(featured)
