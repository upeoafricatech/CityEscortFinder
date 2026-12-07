from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Subquery
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from apps.profiles.models import Profile

from .daraja import callback_origin, configured_sandbox, encryption, sandbox_enabled
from .daraja_forms import DarajaCredentialsForm, DarajaTestPaymentForm
from .models import (
    BillingConfiguration,
    DarajaSandboxConfiguration,
    DarajaSandboxPayment,
    MembershipReceipt,
    OfflinePaymentSubmission,
)


class BillingConfigurationForm(forms.ModelForm):
    class Meta:
        model = BillingConfiguration
        fields = ("mpesa_till", "mpesa_enabled")
        labels = {"mpesa_till": "Business Till number", "mpesa_enabled": "Offer M-Pesa Till at checkout"}
        widgets = {"mpesa_till": forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"})}

    def clean(self):
        values = super().clean()
        if values.get("mpesa_enabled") and not values.get("mpesa_till") and "mpesa_till" not in self.errors:
            self.add_error("mpesa_till", "Enter your approved Business Till number to enable checkout.")
        return values


@sensitive_post_parameters("consumer_key", "consumer_secret", "passkey", "phone")
@require_http_methods(["GET", "POST"])
def owner_billing(request, site):
    if not request.user.is_superuser:
        raise PermissionDenied
    action = request.POST.get("action", "save-till") if request.method == "POST" else ""
    method = request.GET.get("method", "daraja")
    if method not in {"daraja", "till", "south-africa"}:
        method = "daraja"
    till_settings = BillingConfiguration.objects.filter(pk=1).first()
    form = BillingConfigurationForm(
        request.POST if action == "save-till" else None, instance=till_settings,
    )
    credentials_form = DarajaCredentialsForm(request.POST if action == "connect-daraja" else None)
    test_form = DarajaTestPaymentForm(request.POST if action == "test-daraja" else None)
    if action == "save-till":
        method = "till"
        if form.is_valid():
            BillingConfiguration.objects.update_or_create(pk=1, defaults=form.cleaned_data)
            messages.success(request, "Billing settings saved.")
            return redirect(f"{request.path}?method=till")
    if action == "connect-daraja" and credentials_form.is_valid() and credentials_form.connect():
        messages.success(request, "Sandbox credentials verified and encrypted.")
        return redirect(f"{request.path}?method=daraja")
    if action == "test-daraja" and test_form.is_valid() and test_form.send():
        messages.success(request, "Test payment sent. The sandbox will verify the result automatically.")
        return redirect(f"{request.path}?method=daraja#sandbox-payments")

    sandbox = configured_sandbox() is not None
    origin = callback_origin()
    connection = DarajaSandboxConfiguration.objects.filter(pk=1).first() if sandbox else None
    attempts = DarajaSandboxPayment.objects.select_related("owner", "receipt").order_by("-created_at")[:12] if sandbox_enabled() else []
    matched_receipts = MembershipReceipt.objects.filter(
        reference=OuterRef("reference"), subscription__owner_id=OuterRef("owner_id"),
        subscription__country_id="KE", amount=OuterRef("amount"),
        term_days=OuterRef("term_days"), currency="KES",
    )
    profiles = Profile.objects.available().filter(owner_id=OuterRef("owner_id"))
    submissions = (
        OfflinePaymentSubmission.objects.select_related("owner")
        .annotate(confirmed=Exists(matched_receipts), profile_id=Subquery(profiles.values("pk")[:1]))
        .order_by("confirmed", "-submitted_at", "-pk")
    )
    return render(request, "admin/owner_billing.html", {
        **site.each_context(request), "title": "Billing", "form": form,
        "method": method,
        "mpesa_enabled": bool(till_settings and till_settings.mpesa_enabled),
        "sandbox_enabled": sandbox_enabled(),
        "sandbox_key_ready": encryption() is not None,
        "sandbox_connected": sandbox,
        "connection_checked_at": connection.connection_checked_at if connection else None,
        "callback_origin": origin,
        "credentials_form": credentials_form,
        "test_form": test_form,
        "attempts": attempts,
        "submissions": Paginator(submissions, 25).get_page(request.GET.get("page")),
    })
