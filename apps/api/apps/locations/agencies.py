from rest_framework import generics, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny

from .models import MassageAgency
from .views import CitySerializer


class AgencyPagination(PageNumberPagination):
    page_size = 24


class MassageAgencySerializer(serializers.ModelSerializer):
    city = CitySerializer()

    class Meta:
        model = MassageAgency
        fields = ["id", "name", "description", "website", "city"]


class MassageAgencyList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = MassageAgencySerializer
    pagination_class = AgencyPagination

    def get_queryset(self):
        return MassageAgency.published().select_related("city__region")
