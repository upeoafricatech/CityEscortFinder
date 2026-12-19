from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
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
    till = serializers.RegexField(r"^[0-9]{5,12}$", required=False)
    paybill = serializers.RegexField(r"^[0-9]{5,12}$", required=False)
    account = serializers.RegexField(r"^[0-9]{4,32}$", required=False)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)

    def validate(self, attrs):
        if ("till" in attrs) == ("paybill" in attrs) or ("paybill" in attrs) != ("account" in attrs):
            raise serializers.ValidationError("Choose one payment method and include its destination.")
        return attrs


class ReferenceCorrection(serializers.Serializer):
    previous = serializers.RegexField(r"^[A-Za-z0-9]{8,20}$")
    reference = serializers.RegexField(r"^[A-Za-z0-9]{8,20}$")


class MyTillCheckout(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = TillPaymentSubmission

    def get_serializer_class(self):
        return ReferenceCorrection if self.request.method == "PATCH" else super().get_serializer_class()

    @transaction.atomic
    def patch(self, request):
        form = self.get_serializer(data=request.data)
        form.is_valid(raise_exception=True)
        previous = form.validated_data["previous"].upper()
        reference = form.validated_data["reference"].upper()
        # Staff reconciliation also locks the owner before matching the payment.
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        entries = OfflinePaymentSubmission.objects.filter(owner=request.user)
        payment = entries.select_for_update().filter(reference=previous).first()
        if not payment or MembershipReceipt.objects.filter(reference__iexact=previous).exists():
            return Response({"detail": "Refresh Billing to see the current payment status."}, status=409)
        if (entries.exclude(pk=payment.pk).filter(reference=reference).exists()
                or MembershipReceipt.objects.filter(reference__iexact=reference).exists()):
            return Response({"detail": "This transaction code is already recorded."}, status=409)
        if previous != reference:
            payment.reference = reference
            payment.save(update_fields=["reference"])
        return Response({"reference": reference})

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
        config = BillingConfiguration.objects.filter(pk=1).first()
        if not config or not rate:
            return Response({"method": None})
        quote = {"amount": f"{rate.price_at(timezone.now()):.2f}", "currency": "KES"}
        methods = {"method": {**quote, "till": config.mpesa_till} if config.mpesa_enabled else None}
        if config.paybill_enabled:
            methods["paybill"] = {**quote, "paybill": config.paybill_number, "account": config.paybill_account}
        pending = OfflinePaymentSubmission.with_receipt_status().filter(
            owner=request.user, rate=rate, confirmed=False,
        ).order_by("-submitted_at", "-pk").values_list("reference", flat=True).first()
        if pending:
            methods["pending_reference"] = pending
        return Response(methods)

    @transaction.atomic
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        reference = data["reference"].upper()
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        config = BillingConfiguration.objects.select_for_update().filter(pk=1).first()
        existing = OfflinePaymentSubmission.objects.filter(owner=request.user, reference=reference).first()
        if existing:
            if (existing.till_number != data.get("paybill", data.get("till"))
                    or existing.paybill_account != data.get("account", "") or existing.amount != data["amount"]
                    or not existing.rate_id or existing.rate.plan.slug != data["plan"]
                    or existing.term_days != data["days"] or existing.rate.country_id != data["country"]):
                return Response({"detail": "This code already belongs to another submission."}, status=409)
            return Response({"reference": existing.reference})
        rate = self.rate_for(request.user, data)
        bank = "paybill" in data
        if not config or not rate or not (config.paybill_enabled if bank else config.mpesa_enabled):
            return Response({"detail": "This payment method is unavailable for this listing and plan."}, status=400)
        destination = config.paybill_number if bank else config.mpesa_till
        price = rate.price_at(timezone.now())
        if (data.get("paybill", data.get("till")) != destination or data["amount"] != price
                or bank and data["account"] != config.paybill_account):
            return Response({"detail": "Payment details have changed. If you already paid, contact support with the transaction code."}, status=409)
        if MembershipReceipt.objects.filter(reference__iexact=reference).exists():
            return Response({"detail": "This transaction code has already been recorded."}, status=409)
        submission, _ = OfflinePaymentSubmission.objects.get_or_create(
            owner=request.user, reference=reference,
            defaults={
                "rate": rate, "till_number": destination, "paybill_account": data.get("account", ""),
                "plan_name": rate.plan.name, "term_days": rate.duration_days, "amount": price,
            },
        )
        return Response({"reference": submission.reference})
