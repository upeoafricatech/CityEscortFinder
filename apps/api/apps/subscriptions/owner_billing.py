from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.models import CHANGE, LogEntry
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .daraja import (
    callback_origin,
    configured_provider,
    configured_sandbox,
    encryption,
    sandbox_enabled,
)
from .daraja_forms import DarajaCredentialsForm, DarajaTestPaymentForm
from .finance import CollectionSettings
from .models import (
    BillingConfiguration,
    DarajaSandboxConfiguration,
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


class PayBillForm(forms.ModelForm):
    class Meta:
        model = BillingConfiguration
        fields = ("paybill_number", "paybill_account", "paybill_enabled")
        labels = {"paybill_number": "PayBill business number", "paybill_account": "Account number or shortcode",
                  "paybill_enabled": "Offer bank PayBill at checkout"}

    def clean(self):
        values = super().clean()
        if values.get("paybill_enabled"):
            for name in ("paybill_number", "paybill_account"):
                if not values.get(name) and name not in self.errors:
                    self.add_error(name, "Required to offer PayBill at checkout.")
        return values


class AbsaForm(forms.ModelForm):
    class Meta:
        model = BillingConfiguration
        fields = ("absa_beneficiary", "absa_account", "absa_enabled")
        labels = {"absa_beneficiary": "Company account name", "absa_account": "Full account number",
                  "absa_enabled": "Offer direct Absa transfers at checkout"}
        widgets = {"absa_account": forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"})}

    def clean(self):
        values = super().clean()
        if values.get("absa_enabled"):
            for field in ("absa_account", "absa_beneficiary"):
                if not values.get(field) and field not in self.errors:
                    self.add_error(field, "Required to accept direct transfers.")
        return values


@sensitive_post_parameters("absa_account", "consumer_key", "consumer_secret", "passkey", "phone", "paybill_account")
@require_http_methods(["GET", "POST"])
def owner_billing(request, site):
    if not request.user.is_superuser:
        raise PermissionDenied
    action = request.POST.get("action", "save-till") if request.method == "POST" else ""
    method = request.GET.get("method", "paybill")
    if action in {"connect-daraja", "test-daraja"}:
        method = "daraja"
    if method not in {"daraja", "till", "absa", "paybill", "offline", "icons", "support"}:
        method = "daraja"
    till_settings = BillingConfiguration.objects.filter(pk=1).first()
    options = None
    if method in {"offline", "daraja", "icons", "support"}:
        options = CollectionSettings(request.POST if action == "options" else None,
                                     request.FILES or None, instance=till_settings, section=method)
        if action == "options" and options.is_valid():
            options.store()
            messages.success(request, "Checkout settings saved.")
            return redirect(f"{request.path}?method={method}")
    absa_form = AbsaForm(request.POST if action == "save-absa" else None, instance=till_settings)
    if action == "save-absa":
        method = "absa"
        if absa_form.is_valid():
            with transaction.atomic():
                config, _ = BillingConfiguration.objects.update_or_create(pk=1, defaults=absa_form.cleaned_data)
                LogEntry.objects.log_actions(
                    user_id=request.user.pk, queryset=[config], action_flag=CHANGE,
                    change_message="Updated direct Absa transfer settings.",
                )
            messages.success(request, "Absa transfer settings saved.")
            return redirect(f"{request.path}?method=absa")
    bank_form = PayBillForm(request.POST if action == "save-paybill" else None, instance=till_settings)
    if action == "save-paybill":
        method = "paybill"
        if bank_form.is_valid():
            with transaction.atomic():
                config, _ = BillingConfiguration.objects.update_or_create(pk=1, defaults=bank_form.cleaned_data)
                LogEntry.objects.log_actions(
                    user_id=request.user.pk, queryset=[config], action_flag=CHANGE,
                    change_message="Updated bank PayBill checkout settings.",
                )
            messages.success(request, "Bank PayBill settings saved.")
            return redirect(f"{request.path}?method=paybill")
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
        return redirect(f"{request.path}?method=daraja")

    live = settings.APP_ENV == "production"
    sandbox = configured_sandbox() is not None
    origin = callback_origin()
    connection = DarajaSandboxConfiguration.objects.filter(pk=1).first() if sandbox else None
    return render(request, "admin/owner_billing.html", {
        **site.each_context(request), "title": "Payment methods", "form": form,
        "method": method, "offline_on": bool(till_settings and till_settings.offline_enabled),
        "absa_form": absa_form, "absa_enabled": bool(till_settings and till_settings.absa_enabled),
        "bank_form": bank_form, "paybill_enabled": bool(till_settings and till_settings.paybill_enabled),
        "mpesa_enabled": bool(till_settings and till_settings.mpesa_enabled),
        "sandbox_enabled": sandbox_enabled(),
        "sandbox_key_ready": encryption() is not None,
        "sandbox_connected": sandbox,
        "connection_checked_at": connection.connection_checked_at if connection else None,
        "callback_origin": origin,
        "credentials_form": credentials_form,
        "test_form": test_form,
        "tab": "methods", "options": options, "config": till_settings, "live": live,
        "stk_on": bool(till_settings and origin and configured_provider()
                       and (till_settings.live_stk_enabled if live else till_settings.stk_enabled)),
    })
