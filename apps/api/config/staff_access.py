from smtplib import SMTPException
from urllib.parse import urlsplit

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.debug import SafeExceptionReporterFilter
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from apps.accounts.models import ApprovedStaffEmail, ConsoleAccess, OwnerBootstrap
from config.platform_settings import brand_settings, sender_address

LEGACY_STAFF_SESSION = "owner_console_user"
STAFF_SESSION = "owner_console_user_v2"


class OwnerExceptionReporterFilter(SafeExceptionReporterFilter):
    def is_active(self, request):
        return True

    def cleanse_setting(self, key, value):
        if key in {"ADMIN_EMAIL_DOMAINS", "ADMIN_BOOTSTRAP_EMAIL", "ADMIN_INVITE_EMAILS"}:
            return self.cleansed_substitute
        return super().cleanse_setting(key, value)


PERSONAL_DOMAINS = frozenset({
    "gmail.com", "googlemail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com",
    "icloud.com", "aol.com", "proton.me", "protonmail.com", "msn.com", "me.com", "gmx.com",
    "mail.com", "yahoo.co.uk", "hotmail.co.uk", "outlook.co.za",
})


def accepted_domains():
    return settings.ADMIN_EMAIL_DOMAINS - PERSONAL_DOMAINS


def eligible_email(email):
    try:
        validate_email(email.strip())
    except ValidationError:
        return False
    return email.strip().rpartition("@")[2].lower() in accepted_domains()


def invitation_approval(email, *, lock=False):
    email = email.lower()
    if not eligible_email(email):
        return None
    if email in settings.ADMIN_INVITE_EMAILS:
        return "deployment"
    records = ApprovedStaffEmail.objects.select_for_update() if lock else ApprovedStaffEmail.objects
    return records.filter(email=email).values_list("pk", flat=True).first()


def console_role(user):
    if user.is_superuser:
        return ConsoleAccess.Role.ADMIN
    role = getattr(getattr(user, "console", None), "role", "")
    return role if role in ConsoleAccess.Role.values and role != "admin" else ""


def eligible_owner(user):
    return bool(
        user.is_authenticated
        and user.is_active
        and user.trashed_at is None
        and user.is_staff
        and bool(console_role(user))
        and (user.console_access_granted or eligible_email(user.email))
    )


def pending_owner(user):
    return (
        user is not None
        and not user.is_active
        and user.sessions_revoked_at is None
        and user.trashed_at is None
        and not user.has_usable_password()
        and user.is_staff
        and bool(console_role(user))
        and bool(invitation_approval(user.email))
    )


class OwnerAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(label="Work email", max_length=254)
    error_messages = {
        "invalid_login": "Wrong email or password.",
        "inactive": "Wrong email or password.",
    }

    def clean_username(self):
        return self.cleaned_data["username"].lower()

    def confirm_login_allowed(self, user):
        if not eligible_owner(user):
            raise self.get_invalid_login_error()


class OwnerInvitationToken(PasswordResetTokenGenerator):
    key_salt = "cityescortfinder.owner_invitation"

    def _make_hash_value(self, user, timestamp):
        approval = invitation_approval(user.email)
        return f"{super()._make_hash_value(user, timestamp)}:{approval}"


invitation_tokens = OwnerInvitationToken()


@transaction.atomic
def issue_owner_invitation(email, role="admin"):
    if role not in ConsoleAccess.Role.values:
        raise ValidationError("Select a staff role.")
    email = email.strip().lower()
    if not eligible_email(email):
        raise ValidationError("Use a work email from an approved administrator domain.")
    if not invitation_approval(email, lock=True):
        raise ValidationError("Approve this exact address in Settings → Staff & sign-in first.")
    users = get_user_model().objects
    owner = users.select_for_update().filter(email__iexact=email).first()
    if owner is None:
        try:
            with transaction.atomic():
                owner = users.create_user(
                    email, password=None, is_active=False, console_access_granted=True,
                    is_staff=True, is_superuser=role == "admin",
                )
        except IntegrityError as error:
            raise ValidationError(
                "An account already exists for that email."
            ) from error
    elif not pending_owner(owner):
        raise ValidationError("An account already exists for that email.")
    else:
        owner.set_unusable_password()
        owner.console_access_granted = True
        owner.save(update_fields=["password", "console_access_granted"])
    from .console_roles import assign_permissions
    assign_permissions(owner, role)
    owner.is_superuser = role == "admin"
    owner.save(update_fields=["is_superuser"])
    ConsoleAccess.objects.update_or_create(user=owner, defaults={"role": role})
    return f"{owner.pk}:{invitation_tokens.make_token(owner)}"


class OwnerPasswordForm(forms.Form):
    email = forms.EmailField(label="Work email")
    password = forms.CharField(
        label="New password",
        strip=False,
        max_length=128,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    confirmation = forms.CharField(
        label="Confirm password",
        strip=False,
        max_length=128,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def check_passwords(self, owner, data):
        if data["password"] != data["confirmation"]:
            self.add_error("confirmation", "Enter the same password again.")
            return
        try:
            validate_password(data["password"], owner)
        except ValidationError as error:
            self.add_error("password", error)


class OwnerBootstrapForm(OwnerPasswordForm):
    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        users = get_user_model().objects
        self.owner = users.model(
            email=data["email"].lower(),
            is_staff=True,
            is_superuser=True,
            console_access_granted=True,
        )
        if not eligible_email(self.owner.email) or not (
            self.owner.email == settings.ADMIN_BOOTSTRAP_EMAIL.strip().lower()
            or invitation_approval(self.owner.email)
        ):
            self.add_error("email", "Use the approved work address configured for first-owner setup.")
        if users.filter(email__iexact=self.owner.email).exists():
            self.add_error("email", "Use an email without an existing account.")
        self.check_passwords(self.owner, data)
        return data

    def activate(self):
        self.owner.set_password(self.cleaned_data["password"])
        self.owner.save(force_insert=True)


class OwnerSignupForm(OwnerPasswordForm):
    field_order = ["email", "invitation", "password", "confirmation"]
    invitation = forms.CharField(
        label="Invitation code",
        max_length=130,
        widget=forms.PasswordInput(attrs={"autocomplete": "off"}),
    )

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        uid, _, token = data["invitation"].partition(":")
        if not invitation_approval(data["email"], lock=True):
            raise ValidationError("The email or invitation code could not be verified.")
        try:
            owner = get_user_model().objects.select_for_update().filter(pk=uid).first()
        except (ValueError, ValidationError):
            owner = None
        if (
            not pending_owner(owner)
            or owner.email.casefold() != data["email"].casefold()
            or not invitation_tokens.check_token(owner, token)
        ):
            raise ValidationError("The email or invitation code could not be verified.")
        self.check_passwords(owner, data)
        self.owner = owner
        return data

    def activate(self):
        self.owner.set_password(self.cleaned_data["password"])
        self.owner.is_active = True
        self.owner.save(update_fields=["password", "is_active"])


def bootstrap_open(request):
    return (
        settings.ADMIN_BOOTSTRAP_ENABLED
        and urlsplit(f"//{request.get_host()}").hostname
        in {"localhost", "127.0.0.1", "::1"}
        and OwnerBootstrap.objects.filter(pk=1, claimed_at__isnull=True).exists()
        and not get_user_model().objects.filter(is_superuser=True).exists()
    )


@never_cache
@csrf_protect
@sensitive_post_parameters("password", "confirmation", "invitation")
@require_http_methods(["GET", "POST"])
def owner_signup(request):
    first_owner = bootstrap_open(request)
    if request.method == "POST":
        with transaction.atomic():
            if first_owner:
                state = OwnerBootstrap.objects.select_for_update().get(pk=1)
                first_owner = (
                    state.claimed_at is None
                    and not get_user_model().objects.filter(is_superuser=True).exists()
                )
            form_class = OwnerBootstrapForm if first_owner else OwnerSignupForm
            form = form_class(request.POST)
            if form.is_valid():
                try:
                    with transaction.atomic():
                        if first_owner and not OwnerBootstrap.objects.filter(
                            pk=1, claimed_at__isnull=True
                        ).update(claimed_at=timezone.now()):
                            raise ValidationError(
                                "First-owner setup is already complete. Use an invitation."
                            )
                        form.activate()
                except IntegrityError:
                    form.add_error("email", "Use an email without an existing account.")
                except ValidationError as error:
                    form.add_error(None, error)
                else:
                    return redirect("admin:login")
    else:
        form = (
            OwnerBootstrapForm(initial={"email": settings.ADMIN_BOOTSTRAP_EMAIL})
            if first_owner
            else OwnerSignupForm()
        )
    brand = brand_settings()
    return render(
        request,
        "admin/owner_signup.html",
        {"form": form, "console_brand": brand, "site_header": brand.get("brand_name") or settings.APP_NAME, "first_owner": first_owner},
    )


class OwnerInviteForm(forms.Form):
    role = forms.ChoiceField(choices=ConsoleAccess.Role.choices, initial="support", required=False,
                             help_text="Account help is the default when no role is selected.")
    email = forms.EmailField(label="Email address")
    send_email = forms.BooleanField(label="Email the invitation", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not settings.EMAIL_HOST:
            self.fields.pop("send_email")


@require_http_methods(["GET", "POST"])
def owner_invite(request, site):
    form = OwnerInviteForm(request.POST if request.method == "POST" else None)
    context = {
        **site.each_context(request),
        "title": "Invite staff",
        "form": form,
    }
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].lower()
        try:
            code = issue_owner_invitation(email, form.cleaned_data["role"] or "support")
        except ValidationError as error:
            form.add_error("email", error)
        else:
            context.update(invitee=email, invitation_code=code)
            if form.cleaned_data.get("send_email"):
                url = request.build_absolute_uri(reverse("owner-signup"))
                try:
                    send_mail(
                        f"Your {context['site_header']} console invitation",
                        f"Activate console access at {url}\n\nInvitation code: {code}",
                        sender_address(),
                        [email],
                    )
                    context["delivered"] = True
                except (SMTPException, OSError):
                    context["delivery_failed"] = True
    return render(request, "admin/owner_invite.html", context)
