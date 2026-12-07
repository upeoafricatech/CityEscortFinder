from django.db import transaction
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.profiles.models import Profile

from .manual_payment import manual_membership_rates
from .models import BillingConfiguration, MembershipReceipt, OfflinePaymentSubmission


class TillCheckoutSelection(serializers.Serializer):
    plan = serializers.SlugField(max_length=50)
    country = serializers.CharField(max_length=2)
    days = serializers.IntegerField(min_value=1, max_value=32767)


class TillPaymentSubmission(TillCheckoutSelection):
    reference = serializers.RegexField(r"^[A-Za-z0-9]{8,20}$", trim_whitespace=True)
    till = serializers.RegexField(r"^[0-9]{5,12}$")
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)


class MyTillCheckout(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = TillPaymentSubmission

    @staticmethod
    def rate_for(user, data):
        if data["country"] != "KE" or not Profile.objects.available().filter(
            owner=user, city__region__country_id="KE"
        ).exclude(moderation_status=Profile.Moderation.RESTRICTED).exists():
            return None
        return manual_membership_rates().filter(
            country_id="KE", country__currency="KES", country__listed_in_directory=True,
            plan__slug=data["plan"], duration_days=data["days"],
        ).first()

    def get(self, request):
        selection = TillCheckoutSelection(data=request.query_params)
        selection.is_valid(raise_exception=True)
        rate = self.rate_for(request.user, selection.validated_data)
        config = BillingConfiguration.objects.filter(mpesa_enabled=True).first()
        if not config or not rate:
            return Response({"method": None})
        return Response({
            "method": {"till": config.mpesa_till, "amount": str(rate.amount), "currency": "KES"}
        })

    @transaction.atomic
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        reference = data["reference"].upper()
        existing = OfflinePaymentSubmission.objects.filter(owner=request.user, reference=reference).first()
        if existing:
            return Response({"reference": existing.reference})
        config = BillingConfiguration.objects.select_for_update().filter(mpesa_enabled=True).first()
        rate = self.rate_for(request.user, data)
        if not config or not rate:
            return Response({"detail": "M-Pesa Till is unavailable for this listing and plan."}, status=400)
        if data["till"] != config.mpesa_till or data["amount"] != rate.amount:
            return Response({"detail": "Payment details have changed. If you already paid, contact support with the transaction code."}, status=409)
        if MembershipReceipt.objects.filter(reference__iexact=reference).exists():
            return Response({"detail": "This transaction code has already been recorded."}, status=409)
        submission, _ = OfflinePaymentSubmission.objects.get_or_create(
            owner=request.user, reference=reference,
            defaults={
                "rate": rate, "till_number": config.mpesa_till,
                "plan_name": rate.plan.name, "term_days": rate.duration_days, "amount": rate.amount,
            },
        )
        return Response({"reference": submission.reference})
