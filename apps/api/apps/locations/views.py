from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Area, City, Country, Region


class CitySerializer(serializers.ModelSerializer):
    region = serializers.CharField(source="region.name")
    country = serializers.CharField(source="region.country_id")

    class Meta:
        model = City
        fields = ["id", "name", "region", "region_id", "country"]


class CountrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Country
        fields = ["code", "name", "currency", "division_label"]


class AreaSerializer(serializers.ModelSerializer):
    city = serializers.UUIDField(source="city_id")
    parent = serializers.UUIDField(source="parent_id", allow_null=True)
    parent_name = serializers.CharField(source="parent.name", allow_null=True)

    class Meta:
        model = Area
        fields = ["id", "name", "city", "parent", "parent_name"]


class LocationsSerializer(serializers.Serializer):
    countries = CountrySerializer(many=True)
    cities = CitySerializer(many=True)
    areas = AreaSerializer(many=True)


class LocationList(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = LocationsSerializer

    @extend_schema(responses=LocationsSerializer)
    def get(self, request):
        countries = Country.objects.filter(enabled=True)
        cities = City.objects.filter(region__country__enabled=True).select_related(
            "region"
        )
        return Response(
            self.get_serializer(
                {
                    "countries": countries,
                    "cities": cities,
                    "areas": Area.objects.filter(
                        city__region__country__enabled=True
                    ).select_related("parent"),
                }
            ).data
        )


class RegionSerializer(serializers.ModelSerializer):
    country = serializers.CharField(source="country_id")

    class Meta:
        model = Region
        fields = ["id", "name", "country"]


class CatalogCountrySerializer(CountrySerializer):
    class Meta(CountrySerializer.Meta):
        fields = [*CountrySerializer.Meta.fields, "enabled"]


class LocationCatalogSerializer(serializers.Serializer):
    countries = CatalogCountrySerializer(many=True)
    regions = RegionSerializer(many=True)
    cities = CitySerializer(many=True)
    areas = AreaSerializer(many=True)


class LocationCatalog(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = LocationCatalogSerializer

    @extend_schema(responses=LocationCatalogSerializer)
    def get(self, request):
        countries = Country.objects.filter(listed_in_directory=True)
        cities = City.objects.filter(
            listed_in_directory=True,
            region__country__in=countries,
        )
        return Response(
            self.get_serializer(
                {
                    "countries": countries,
                    "regions": Region.objects.filter(
                        pk__in=cities.values("region_id")
                    ).order_by("name", "id"),
                    "cities": cities.select_related("region"),
                    "areas": Area.objects.filter(city__in=cities).select_related(
                        "parent"
                    ),
                }
            ).data
        )
