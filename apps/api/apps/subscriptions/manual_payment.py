from datetime import timedelta
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q

from .models import (
    DarajaSandboxPayment,
    MembershipPlan,
    MembershipRate,
    MembershipReceipt,
    OfflinePaymentSubmission,
    PaymentNotice,
    Subscription,
)
from .terms import membership_window


def manual_membership_rates(audience=MembershipPlan.Audience.INDIVIDUAL):
    return (
        MembershipRate.catalog_rates().filter(
            published=True,
            amount__gt=0,
            country__enabled=True,
            plan__published=True,
            plan__audience=audience,
        )
        .select_related("plan", "country")
        .order_by("plan__display_order", "plan__name", "duration_days")
    )


@transaction.atomic
def record_membership_receipt(*, owner_id, country_id, plan_id, term_days, amount, reference,
                              paid_at, now, method, starts_at=None, credit_until=None):
    current = None
    if starts_at is None:
        audience = MembershipPlan.objects.values_list("audience", flat=True).get(pk=plan_id)
        current, starts_at, _ = membership_window(owner_id, country_id, now, lock=True, audience=audience)
    # A first confirmed payment carries over any remaining owner-authorized time.
    paid_days_start = max(starts_at, credit_until) if credit_until and not current else starts_at
    subscription = Subscription.objects.create(
        owner_id=owner_id,
        country_id=country_id,
        plan_id=plan_id,
        status=Subscription.Status.ACTIVE,
        starts_at=starts_at,
        ends_at=paid_days_start + timedelta(days=term_days),
    )
    receipt = MembershipReceipt.objects.create(
        subscription=subscription, reference=reference, amount=amount,
        paid_at=paid_at, term_days=term_days, recorded_method=method,
    )
    PaymentNotice.objects.create(
        owner_id=owner_id, event=f"receipt-{receipt.pk}",
        title="Sandbox payment confirmed" if reference.startswith("DARAJA-SBX-") else "Payment confirmed",
        message=f"{receipt.currency} {amount:,.2f} received for {subscription.plan.name}. Your {term_days}-day receipt is ready.",
    )
    return receipt


class ManualMembershipPaymentForm(forms.Form):
    rate = forms.ModelChoiceField(
        queryset=MembershipRate.objects.none(), label="Membership rate"
    )
    method = forms.ChoiceField(required=False, choices=[
        ("Till", "M-Pesa Till"), ("PayBill", "Bank PayBill"), ("Absa", "Absa transfer"), ("Offline", "Offline"),
    ])
    reference = forms.CharField(max_length=120, label="Payment reference")
    amount = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=12,
        decimal_places=2,
        label="Amount received",
    )
    paid_at = forms.DateTimeField(label="Payment time")

    def __init__(
        self,
        country_id,
        now,
        *args,
        audience=MembershipPlan.Audience.INDIVIDUAL,
        owner_id=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.now = now
        self.owner_id = owner_id
        rates = manual_membership_rates(audience).filter(country_id=country_id)
        self.submission = None
        if owner_id and self.is_bound:
            reference = self.data.get(self.add_prefix("reference"), "").strip().upper()
            self.submission = OfflinePaymentSubmission.objects.filter(
                owner_id=owner_id, reference=reference, rate__country_id=country_id,
                rate__plan__audience=audience,
            ).first()
        if self.submission:
            rates = MembershipRate.objects.filter(
                Q(pk__in=rates.values("pk")) | Q(pk=self.submission.rate_id)
            ).select_related("plan", "country")
        self.fields["rate"].queryset = rates.select_for_update(of=("self",))

    def clean_reference(self):
        from apps.locations.models import AgencyCapacityRequest

        reference = self.cleaned_data["reference"].upper()
        if reference.startswith("DARAJA-"):
            raise ValidationError("Express references are reconciled in the STK prompts tab.")
        if len(reference) > 120:
            raise ValidationError(
                "Enter a payment reference of at most 120 characters."
            )
        if (OfflinePaymentSubmission.objects.filter(reference=reference, rejected_at__isnull=True)
                .exclude(pk=self.submission.pk if self.submission else None).exists()
                or self.submission and self.submission.rejected_at):
            raise ValidationError("Resolve the conflicting or rejected submission in Finance first.")
        if (
            MembershipReceipt.objects.filter(reference__iexact=reference).exists()
            or AgencyCapacityRequest.objects.filter(
                payment_reference__iexact=reference
            ).exists()
        ):
            raise ValidationError("This payment reference has already been recorded.")
        return reference

    def clean_paid_at(self):
        paid_at = self.cleaned_data["paid_at"]
        if paid_at > self.now:
            raise ValidationError("Enter the time the payment was received.")
        return paid_at

    def clean(self):
        values = super().clean()
        if self.owner_id and DarajaSandboxPayment.unresolved(self.owner_id).exists():
            raise ValidationError("Resolve the outstanding STK payment before recording another payment.")
        rate = values.get("rate")
        amount = values.get("amount")
        paid_at = values.get("paid_at")
        if rate and paid_at and amount is not None:
            submitted = self.submission
            if submitted and values.get("method") and values["method"] != submitted.channel:
                self.add_error("method", "Choose the method on the submitted payment.")
            if submitted and submitted.rate_id != rate.pk:
                self.add_error("rate", "Choose the membership rate for this submitted payment.")
            elif amount != (submitted.amount if submitted else rate.price_at(paid_at)):
                self.add_error("amount", "The amount received must match the selected rate or submitted quote.")
        return values

    def record(self, owner_id, *, starts_at=None, credit_until=None):
        rate = self.cleaned_data["rate"]
        reference = self.cleaned_data["reference"]
        channel = self.submission.channel if self.submission else self.cleaned_data.get("method")
        method = dict(self.fields["method"].choices).get(channel)
        try:
            with transaction.atomic():
                return record_membership_receipt(
                    owner_id=owner_id, country_id=rate.country_id, plan_id=rate.plan_id,
                    term_days=rate.duration_days, amount=self.cleaned_data["amount"],
                    reference=reference, paid_at=self.cleaned_data["paid_at"], now=self.now,
                    starts_at=starts_at, credit_until=credit_until, method=method,
                )
        except IntegrityError:
            if MembershipReceipt.objects.filter(reference__iexact=reference).exists():
                raise ValidationError(
                    "This payment reference has already been recorded."
                ) from None
            raise
