from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.locations.models import AgencyCapacityRequest, MassageAgency
from apps.profiles.models import Profile

from .daraja import configured_provider, live_enabled, sandbox_enabled
from .manual_payment import manual_membership_rates
from .models import (
    PAYBILL_ACCOUNT_PATTERN,
    BillingConfiguration,
    DarajaSandboxPayment,
    MembershipPlan,
    MembershipReceipt,
    OfflinePaymentSubmission,
)


class TillCheckoutSelection(serializers.Serializer):
    plan = serializers.SlugField(max_length=50)
    country = serializers.CharField(max_length=2)
    days = serializers.IntegerField(min_value=1, max_value=32767)


class TillPaymentSubmission(TillCheckoutSelection):
    reference = serializers.RegexField(r"^[A-Za-z0-9]{8,20}$", trim_whitespace=True)
    offline = serializers.CharField(max_length=500, required=False)
    till = serializers.RegexField(r"^[0-9]{5,12}$", required=False)
    paybill = serializers.RegexField(r"^[0-9]{5,12}$", required=False)
    absa_account = serializers.RegexField(r"^[0-9]{6,32}\Z", required=False)
    absa_beneficiary = serializers.CharField(max_length=120, required=False)
    account = serializers.RegexField(PAYBILL_ACCOUNT_PATTERN, required=False)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)

    def validate(self, attrs):
        destination = attrs.keys() & {"till", "offline", "paybill", "account", "absa_account", "absa_beneficiary"}
        if destination not in ({"till"}, {"offline"}, {"paybill", "account"}, {"absa_account", "absa_beneficiary"}):
            raise serializers.ValidationError("Choose one payment method and include its destination.")
        return attrs


class SandboxPush(TillCheckoutSelection):
    phone = serializers.RegexField(r"^254[17][0-9]{8}$")
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)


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
        payment = entries.select_for_update().filter(reference=previous, rejected_at__isnull=True).first()
        if not payment or MembershipReceipt.objects.filter(reference__iexact=previous).exists():
            return Response({"detail": "Refresh Billing to see the current payment status."}, status=409)
        BillingConfiguration.objects.select_for_update().filter(pk=1).first()
        if (OfflinePaymentSubmission.objects.exclude(pk=payment.pk).filter(Q(owner=request.user) | Q(rejected_at__isnull=True), reference=reference).exists()
                or AgencyCapacityRequest.objects.filter(payment_reference__iexact=reference).exists()
                or MembershipReceipt.objects.filter(reference__iexact=reference).exists()):
            return Response({"detail": "This transaction code is already recorded."}, status=409)
        if previous != reference:
            payment.reference = reference
            payment.save(update_fields=["reference"])
        return Response({"reference": reference})

    @staticmethod
    def rate_for(user, data):
        if data["country"] != "KE":
            return None
        if MassageAgency.objects.filter(owner=user, city__region__country_id="KE").exists():
            audience = MembershipPlan.Audience.ORGANISATION
        elif Profile.objects.available().filter(
            owner=user, city__region__country_id="KE"
        ).exclude(moderation_status=Profile.Moderation.RESTRICTED).exists():
            audience = MembershipPlan.Audience.INDIVIDUAL
        else:
            return None
        return manual_membership_rates(audience).filter(
            country_id="KE", country__currency="KES", country__listed_in_directory=True,
            plan__slug=data["plan"], duration_days=data["days"],
        ).first()

    def get(self, request):
        selection = TillCheckoutSelection(data=request.query_params)
        selection.is_valid(raise_exception=True)
        rate = self.rate_for(request.user, selection.validated_data)
        unresolved = DarajaSandboxPayment.unresolved(request.user).first()
        waiting = OfflinePaymentSubmission.with_receipt_status().filter(
            owner=request.user, confirmed=False, rejected_at__isnull=True,
        ).first()
        if (unresolved and (not rate or unresolved.plan_id != rate.plan_id or unresolved.term_days != rate.duration_days
                            or not (sandbox_enabled() or live_enabled()) or unresolved.provider_confirmed_at
                            or request.user.email.endswith("@example.test") != unresolved.is_sandbox)
                or waiting and (not rate or waiting.rate_id != rate.pk)):
            return Response({"method": None, "payment_hold": "activation" if unresolved and unresolved.provider_confirmed_at else "pending"})
        config = BillingConfiguration.objects.filter(pk=1).first()
        if not rate:
            return Response({"method": None})
        config = config or BillingConfiguration()
        quote = {"amount": f"{rate.price_at(timezone.now()):.2f}", "currency": "KES"}
        methods = {"method": {**quote, "till": config.mpesa_till} if config.mpesa_enabled else None}
        if config.method_icons:
            methods["icons"] = config.method_icons
        if config.absa_enabled:
            methods["absa"] = {**quote, "absa_account": config.absa_account, "absa_beneficiary": config.absa_beneficiary}
        if config.paybill_enabled:
            methods["paybill"] = {**quote, "paybill": config.paybill_number, "account": config.paybill_account}
        if config.offline_enabled and config.offline_instructions:
            methods["offline"] = {**quote, "offline": config.offline_instructions}
        from .daraja import callback_origin

        test = sandbox_enabled()
        if (test or live_enabled()) and request.user.email.endswith("@example.test") == test:
            if ((config.stk_enabled if test else config.live_stk_enabled) and callback_origin()
                    and configured_provider() and quote["amount"].endswith(".00")):
                methods["stk"] = quote
            status = DarajaSandboxPayment.objects.filter(
                owner=request.user, plan=rate.plan, term_days=rate.duration_days, is_sandbox=test,
            ).order_by("-created_at").values_list("status", flat=True).first()
            if status or "stk" in methods:
                methods["sandbox"] = test
            if status:
                methods["stk_status"] = status
        latest = OfflinePaymentSubmission.with_receipt_status().filter(
            owner=request.user, rate=rate,
        ).order_by("-submitted_at", "-pk").first()
        if latest and latest.rejected_at:
            methods["rejection"] = latest.rejection_reason
        if latest and latest.confirmed:
            methods["confirmed_reference"] = latest.reference
        pending = OfflinePaymentSubmission.with_receipt_status().filter(
            owner=request.user, rate=rate, confirmed=False, rejected_at__isnull=True,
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
            if (existing.rejected_at or existing.offline_instructions != data.get("offline", "")
                    or existing.absa_account != data.get("absa_account", "")
                    or existing.absa_beneficiary != data.get("absa_beneficiary", "")
                    or existing.till_number != data.get("paybill", data.get("till", ""))
                    or existing.paybill_account != data.get("account", "") or existing.amount != data["amount"]
                    or not existing.rate_id or existing.rate.plan.slug != data["plan"]
                    or existing.term_days != data["days"] or existing.rate.country_id != data["country"]):
                return Response({"detail": "This code already belongs to another submission."}, status=409)
            return Response({"reference": existing.reference})
        rate = self.rate_for(request.user, data)
        transfer = "absa_account" in data
        bank = "paybill" in data
        offline = "offline" in data
        if not config or not rate or not (config.absa_enabled if transfer else config.offline_enabled if offline else config.paybill_enabled if bank else config.mpesa_enabled):
            return Response({"detail": "This payment method is unavailable for this listing and plan."}, status=400)
        destination = "" if transfer or offline else config.paybill_number if bank else config.mpesa_till
        price = rate.price_at(timezone.now())
        if (data.get("paybill", data.get("till", "")) != destination
                or offline and data["offline"] != config.offline_instructions or data["amount"] != price
                or transfer and (data["absa_account"] != config.absa_account
                                 or data["absa_beneficiary"] != config.absa_beneficiary)
                or bank and data["account"] != config.paybill_account):
            return Response({"detail": "Payment details have changed. If you already paid, contact support with the transaction code."}, status=409)
        if OfflinePaymentSubmission.with_receipt_status().filter(
            owner=request.user, confirmed=False, rejected_at__isnull=True,
        ).exists():
            return Response({"detail": "Another payment is awaiting verification. Check Billing before paying again."}, status=409)
        if (OfflinePaymentSubmission.objects.filter(reference=reference, rejected_at__isnull=True).exists()
                or AgencyCapacityRequest.objects.filter(payment_reference__iexact=reference).exists()
                or MembershipReceipt.objects.filter(reference__iexact=reference).exists()):
            return Response({"detail": "This transaction code has already been recorded."}, status=409)
        if DarajaSandboxPayment.unresolved(request.user).exists():
            return Response({"detail": "An STK Push is still pending."}, status=409)
        submission, _ = OfflinePaymentSubmission.objects.get_or_create(
            owner=request.user, reference=reference,
            defaults={
                "absa_account": data.get("absa_account", ""),
                "absa_beneficiary": data.get("absa_beneficiary", ""),
                "offline_instructions": data.get("offline", ""),
                "rate": rate, "till_number": destination, "paybill_account": data.get("account", ""),
                "plan_name": rate.plan.name, "term_days": rate.duration_days, "amount": price,
            },
        )
        return Response({"reference": submission.reference})

class SandboxCheckout(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SandboxPush

    def post(self, request):
        from .daraja import DarajaError, start_payment

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fields = serializer.validated_data
        rate = MyTillCheckout.rate_for(request.user, fields)
        sandbox = configured_provider()
        if not (sandbox and rate
                and fields["amount"] == rate.price_at(timezone.now())
                and BillingConfiguration.objects.filter(pk=1, **({"stk_enabled": True} if sandbox_enabled() else {"live_stk_enabled": True})).exists()):
            return Response({"detail": "STK Push is unavailable for this selection."}, status=400)
        try:
            payment = start_payment(sandbox, request.user, rate, fields["phone"], expected_amount=fields["amount"])
        except DarajaError as error:
            return Response({"detail": str(error)}, status=400)
        return Response({"status": payment.status})
