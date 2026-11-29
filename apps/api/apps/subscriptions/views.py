from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny

from .models import MembershipPlan, MembershipRate


class MembershipRateSerializer(serializers.ModelSerializer):
    country = serializers.CharField(source="country_id")
    country_name = serializers.CharField(source="country.name")
    currency = serializers.CharField(source="country.currency")

    class Meta:
        model = MembershipRate
        fields = ["country", "country_name", "currency", "duration_days", "amount"]


class MembershipPlanSerializer(serializers.ModelSerializer):
    rates = MembershipRateSerializer(many=True)

    class Meta:
        model = MembershipPlan
        fields = ["slug", "name", "audience", "summary", "featured", "rates"]


class PricingList(generics.ListAPIView):
    serializer_class = MembershipPlanSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        rates = MembershipRate.objects.filter(
            published=True, country__listed_in_directory=True, country__enabled=True
        ).select_related("country")
        return (
            MembershipPlan.objects.filter(published=True, rates__in=rates)
            .exclude(slug="prime-vip")
            .distinct()
            .prefetch_related(Prefetch("rates", queryset=rates))
        )


class PricingPreviewList(PricingList):
    """Draft catalog for the loopback development preview."""

    @extend_schema(exclude=True)
    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def get_queryset(self):
        rates = MembershipRate.objects.filter(
            country__listed_in_directory=True
        ).select_related("country")
        return (
            MembershipPlan.objects.filter(rates__in=rates)
            .exclude(slug="prime-vip")
            .distinct()
            .prefetch_related(Prefetch("rates", queryset=rates))
        )
