import json

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.views.decorators.debug import sensitive_variables

from apps.locations.models import MassageAgency
from apps.profiles.models import Profile

from .daraja import (
    DarajaError,
    DarajaSandbox,
    callback_origin,
    configured_sandbox,
    encryption,
    start_payment,
)
from .manual_payment import manual_membership_rates
from .models import DarajaSandboxConfiguration, DarajaSandboxPayment


class DarajaCredentialsForm(forms.Form):
    shortcode = forms.RegexField(r"^[0-9]{5,12}$", label="Sandbox shortcode", widget=forms.TextInput(attrs={"inputmode": "numeric"}))
    consumer_key = forms.RegexField(r"^[A-Za-z0-9_+./=-]+$", max_length=200, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    consumer_secret = forms.RegexField(r"^[A-Za-z0-9_+./=-]+$", max_length=200, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    passkey = forms.RegexField(r"^[A-Za-z0-9_+./=-]+$", max_length=200, label="M-Pesa Express passkey", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    @sensitive_variables()
    def connect(self):
        cipher = encryption()
        if cipher is None:
            self.add_error(None, "Enable sandbox mode and configure the local encryption key first.")
            return False
        if DarajaSandboxPayment.objects.filter(status__in=["starting", "pending"]).exists():
            self.add_error(None, "Wait for pending test payments to finish before replacing credentials.")
            return False
        try:
            DarajaSandbox(self.cleaned_data).token()
        except DarajaError as error:
            self.add_error(None, str(error))
            return False
        DarajaSandboxConfiguration.objects.update_or_create(
            pk=1, defaults={"credentials": cipher.encrypt(json.dumps(self.cleaned_data).encode())}
        )
        return True


class DarajaTestPaymentForm(forms.Form):
    email = forms.EmailField(label="Test member email", help_text="Use a local member whose email ends in @example.test.")
    rate = forms.ModelChoiceField(queryset=manual_membership_rates().none(), label="Kenya membership rate")
    phone = forms.RegexField(
        r"^254[17][0-9]{8}$", label="Sandbox phone number", max_length=12,
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off", "placeholder": "254…"}),
        help_text="Use a test number from your Daraja sandbox app.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["rate"].queryset = (manual_membership_rates() | manual_membership_rates("organisation")).filter(
            country_id="KE", country__currency="KES")
        self.fields["rate"].label_from_instance = lambda rate: f"{rate.plan.name} · {rate.duration_days} days · KES {rate.current_price:g}"

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if not email.endswith("@example.test"):
            raise ValidationError("Use a local test member.")
        return email

    def clean(self):
        data = super().clean()
        email, rate = data.get("email"), data.get("rate")
        if not email or not rate:
            return data
        if rate.plan.audience == "organisation":
            if not MassageAgency.objects.filter(owner__email=email, city__region__country_id="KE").exists():
                raise ValidationError("Choose a Kenya test agency for this plan.")
        elif not Profile.objects.available().filter(
            owner__email=email, city__region__country_id="KE",
        ).exclude(moderation_status=Profile.Moderation.RESTRICTED).exists():
            raise ValidationError("Choose an existing local Kenya test listing.")
        return data

    @sensitive_variables("sandbox")
    def send(self):
        sandbox = configured_sandbox()
        if not sandbox or not callback_origin():
            self.add_error(None, "Connect the sandbox credentials and configure a public HTTPS callback.")
            return False
        user = get_user_model().objects.filter(email=self.cleaned_data["email"]).first()
        try:
            start_payment(sandbox, user, self.cleaned_data["rate"], self.cleaned_data["phone"])
        except DarajaError as error:
            self.add_error(None, str(error))
            return False
        return True
