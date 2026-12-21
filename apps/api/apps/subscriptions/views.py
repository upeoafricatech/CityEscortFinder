from django.db.models import Prefetch
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import (
    BillingPreferences,
    DarajaSandboxPayment,
    MembershipPlan,
    MembershipRate,
    MembershipReceipt,
    OfflinePaymentSubmission,
)
from .receipt_image import receipt_response, with_method


class BillingPreferencesSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillingPreferences
        fields = ["billing_name", "receipt_email"]


class MyBillingPreferences(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BillingPreferencesSerializer

    def get(self, request):
        preferences = BillingPreferences.objects.filter(owner=request.user).first()
        return Response(self.get_serializer(preferences or BillingPreferences()).data)

    def put(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        preferences, _ = BillingPreferences.objects.update_or_create(
            owner=request.user,
            defaults={key: serializer.validated_data.get(key, "") for key in serializer.fields},
        )
        return Response(self.get_serializer(preferences).data)


class MemberReceiptSerializer(serializers.ModelSerializer):
    payment_method = serializers.CharField(read_only=True)
    plan = serializers.CharField(source="subscription.plan.name", default="", read_only=True)
    country = serializers.CharField(source="subscription.country.name", read_only=True)

    class Meta:
        model = MembershipReceipt
        fields = [
            "id", "reference", "payment_method", "plan", "country", "currency", "amount", "paid_at",
            "term_days", "refunded_amount", "refunded_at",
        ]


class ReceiptPagination(PageNumberPagination):
    page_size = 12


class MyMembershipReceipts(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MemberReceiptSerializer
    pagination_class = ReceiptPagination

    def get_paginated_response(self, data):
        response = super().get_paginated_response(data)
        if self.paginator.page.number == 1:
            pending = OfflinePaymentSubmission.with_receipt_status().filter(
                rejected_at__isnull=True,
                owner=self.request.user, confirmed=False,
            ).order_by("-submitted_at", "-pk")
            response.data["pending"] = [
                {"reference": row.reference, "plan": row.plan_name, "amount": str(row.amount),
                 "currency": "KES", "submitted_at": row.submitted_at}
                for row in pending[:12]
            ]
            # Keep provider identifiers and callback URLs out of the member inbox.
            response.data["prompts"] = [
                {"plan": row.plan_name, "amount": str(row.amount), "currency": "KES",
                 "submitted_at": row.created_at, "sandbox": row.is_sandbox,
                 "stage": "activation" if row.provider_confirmed_at else row.status}
                for row in DarajaSandboxPayment.unresolved(self.request.user).order_by("-created_at")[:12]
            ]
        return response

    def get_queryset(self):
        return (
            with_method(MembershipReceipt.objects.filter(subscription__owner=self.request.user))
            .select_related("subscription__plan", "subscription__country")
            .order_by("-paid_at", "-pk")
        )


class MyMembershipReceiptImage(MyMembershipReceipts):
    pagination_class = None

    @extend_schema(responses={(200, "image/png"): OpenApiTypes.BINARY})
    def get(self, request, *args, **kwargs):
        return receipt_response(self.get_object())


class MembershipRateSerializer(serializers.ModelSerializer):
    base_amount = serializers.DecimalField(source="amount", max_digits=12, decimal_places=2, read_only=True)
    amount = serializers.SerializerMethodField()
    offer = serializers.SerializerMethodField()

    def get_amount(self, rate) -> str:
        return f"{rate.price_at(self.context['pricing_time']):.2f}"

    def get_offer(self, rate) -> dict | None:
        plan = rate.plan
        if rate.price_at(self.context["pricing_time"]) >= rate.amount:
            return None
        return {"title": plan.offer_title, "percent": plan.discount_percent, "ends_at": plan.offer_ends_at}

    country = serializers.CharField(source="country_id")
    country_name = serializers.CharField(source="country.name")
    currency = serializers.CharField(source="country.currency")

    class Meta:
        model = MembershipRate
        fields = ["country", "country_name", "currency", "duration_days", "amount", "base_amount", "offer"]


class MembershipPlanSerializer(serializers.ModelSerializer):
    rates = MembershipRateSerializer(many=True)
    bonus_days = serializers.IntegerField(read_only=True)
    features = serializers.ListField(child=serializers.CharField(), source="display_features", read_only=True)

    class Meta:
        model = MembershipPlan
        fields = ["slug", "name", "audience", "summary", "featured", "accent", "directory_tier", "features", "bonus_days", "rates"]


class PricingList(generics.ListAPIView):
    serializer_class = MembershipPlanSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "pricing_time": timezone.now()}

    def get_queryset(self):
        rates = MembershipRate.catalog_rates().filter(
            published=True, country__listed_in_directory=True, country__enabled=True
        ).select_related("country")
        return (
            MembershipPlan.objects.filter(
                archived=False, published=True, rates__in=rates
            )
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
        rates = MembershipRate.catalog_rates().filter(
            country__listed_in_directory=True
        ).select_related("country")
        return (
            MembershipPlan.objects.filter(archived=False, rates__in=rates)
            .distinct()
            .prefetch_related(Prefetch("rates", queryset=rates))
        )
