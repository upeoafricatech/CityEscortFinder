import unicodedata

from django.db import models, transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .contact import calling_code_for_country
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
                    "areas": Area.objects.visible()
                    .filter(city__region__country__enabled=True)
                    .select_related("parent"),
                }
            ).data
        )


class RegionSerializer(serializers.ModelSerializer):
    country = serializers.CharField(source="country_id")

    class Meta:
        model = Region
        fields = ["id", "name", "country"]


class CatalogCountrySerializer(CountrySerializer):
    calling_code = serializers.SerializerMethodField()

    class Meta(CountrySerializer.Meta):
        fields = [*CountrySerializer.Meta.fields, "enabled", "calling_code"]

    def get_calling_code(self, country) -> str:
        return calling_code_for_country(country.pk)


class CatalogCitySerializer(CitySerializer):
    cover_photo_id = serializers.UUIDField(read_only=True, required=False)

    class Meta(CitySerializer.Meta):
        fields = [*CitySerializer.Meta.fields, "cover_photo_id"]


class LocationCatalogSerializer(serializers.Serializer):
    countries = CatalogCountrySerializer(many=True)
    regions = RegionSerializer(many=True)
    cities = CatalogCitySerializer(many=True)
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
        if request.query_params.get("covers") == "1":
            from apps.profiles.models import Profile

            now = timezone.now()
            covers = (
                Profile.objects.published(at=now)
                .filter(city_id=models.OuterRef("pk"))
                .with_directory_tier(at=now)
                .with_card_photo()
                .filter(card_photo_id__isnull=False)
                .order_by("-directory_tier", "-created_at", "id")
            )
            cities = cities.annotate(cover_photo_id=models.Subquery(covers.values("card_photo_id")[:1]))
        return Response(
            self.get_serializer(
                {
                    "countries": countries,
                    "regions": Region.objects.filter(
                        pk__in=cities.values("region_id")
                    ).order_by("name", "id"),
                    "cities": cities.select_related("region"),
                    "areas": Area.objects.visible()
                    .filter(city__in=cities)
                    .select_related("parent"),
                }
            ).data
        )


class LocationAdditionSerializer(serializers.Serializer):
    country = serializers.RegexField(r"^[A-Z]{2}$")
    city = serializers.UUIDField(required=False)
    parent = serializers.UUIDField(required=False)
    name = serializers.CharField(max_length=100)

    def validate_name(self, value):
        name = " ".join(unicodedata.normalize("NFC", value).split())
        if (
            len(name) < 2
            or not any(char.isalpha() for char in name)
            or any(
                unicodedata.category(char)[0] not in "LMN" and char not in " .-'’()–"
                for char in name
            )
        ):
            raise ValidationError("Enter the name of a public place.")
        return name

    def validate(self, attrs):
        if "parent" in attrs and "city" not in attrs:
            raise ValidationError({"city": "Choose a city or town first."})
        return attrs


class LocationAdditionResult(serializers.Serializer):
    city = CitySerializer()
    area = AreaSerializer(allow_null=True)


class LocationAddition(generics.GenericAPIView):
    serializer_class = LocationAdditionSerializer
    throttle_scope = "location_addition"

    @extend_schema(responses={200: LocationAdditionResult})
    @transaction.atomic
    def post(self, request):
        if not request.user.email_verified_at:
            raise PermissionDenied(
                "Confirm your email before adding a shared location."
            )
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Serialize additions within a country so concurrent submissions reuse the same place.
        country = (
            Country.objects.select_for_update()
            .filter(code=data["country"], listed_in_directory=True)
            .first()
        )
        if country is None:
            raise ValidationError({"country": "Choose a country from the directory."})

        cities = City.objects.filter(region__country=country).select_related("region")
        name = data["name"]
        area = None
        if "city" not in data:
            matches = cities.filter(name__iexact=name)
            city = matches.filter(listed_in_directory=True).first()
            if city is None:
                if matches.exists():
                    raise ValidationError(
                        {
                            "name": "This place is managed by the directory. Contact support to have it listed."
                        }
                    )
                region, _ = Region.objects.get_or_create(
                    country=country, name="Unassigned"
                )
                city = City.objects.create(
                    region=region, name=name, listed_in_directory=True
                )
        else:
            city = cities.filter(pk=data["city"], listed_in_directory=True).first()
            if city is None:
                raise ValidationError(
                    {"city": "Choose a city or town in this country."}
                )
            parent = None
            areas = Area.objects.filter(city=city).select_related("parent")
            if "parent" in data:
                parent = areas.filter(
                    pk=data["parent"], parent__isnull=True, approved=True
                ).first()
                if parent is None:
                    raise ValidationError(
                        {"parent": "Choose a neighbourhood in this city or town."}
                    )
            area = areas.filter(name__iexact=name).first()
            if area is None:
                area = Area.objects.create(city=city, name=name, parent=parent)
            elif not area.publicly_visible:
                raise ValidationError(
                    {
                        "name": "This place is unavailable. Contact support if it should be listed."
                    }
                )
            elif area.parent_id != (parent.pk if parent else None):
                raise ValidationError(
                    {
                        "name": "This name already exists under a different location in this city."
                    }
                )
        return Response(LocationAdditionResult({"city": city, "area": area}).data)
