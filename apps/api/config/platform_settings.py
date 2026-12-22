from email.utils import formataddr, parseaddr
from io import BytesIO

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.mail import get_connection
from django.db import transaction
from django.db.models.functions import Length
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_GET, require_http_methods
from PIL import Image, UnidentifiedImageError

from apps.accounts.models import ApprovedStaffEmail, PlatformSettings

from .settings_connections import check_connection


class Appearance(forms.Form):
    brand_name = forms.RegexField(r"^[^\r\n]+$", max_length=60, required=False, label="Platform name")
    short_name = forms.CharField(max_length=16, required=False, label="App short name")
    tagline = forms.CharField(max_length=100, required=False, label="Homepage headline")
    description = forms.CharField(max_length=200, required=False, label="Site description", widget=forms.Textarea(attrs={"rows": 2}))
    operator_name = forms.CharField(max_length=100, required=False, label="Legal operator",
                                    help_text="Registered company name shown publicly and saved on new receipts.",
                                    widget=forms.TextInput(attrs={"placeholder": "Registered company name"}))
    privacy_email = forms.EmailField(required=False, label="Privacy contact", widget=forms.EmailInput(attrs={"placeholder": "privacy@company.com"}))
    app_icon = forms.FileField(required=False, label="App icon")
    remove_app_icon = forms.BooleanField(required=False, label="Remove app icon")
    primary_color = forms.RegexField(r"^#[0-9a-fA-F]{6}$", required=False, label="Primary color", help_text="Six-digit hex color. Clear to use the brand default.")
    dark_accent = forms.RegexField(r"^#[0-9a-fA-F]{6}$", required=False, label="Dark theme accent", help_text="Used for links and accents on dark surfaces.")
    logo = forms.FileField(required=False, label="Header logo", help_text="PNG, JPEG or WebP, up to 2 MB.")
    remove_logo = forms.BooleanField(required=False, label="Remove current logo")
    favicon = forms.FileField(required=False, label="Browser icon", help_text="Use a square image for the sharpest result.")
    remove_favicon = forms.BooleanField(required=False, label="Remove current browser icon")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for key, placeholder in {"brand_name": settings.APP_NAME, **settings.BRAND_PLACEHOLDERS}.items():
            self.fields[key].widget.attrs["placeholder"] = placeholder
        for key in ("logo", "favicon", "app_icon"):
            self.fields[key].widget.attrs["accept"] = "image/png,image/jpeg,image/webp"

    def clean(self):
        data = super().clean()
        for field in ("logo", "favicon", "app_icon"):
            upload = data.get(field)
            if not upload:
                continue
            try:
                if upload.size > 2_000_000 or data.get("remove_" + field):
                    raise ValueError
                with Image.open(upload, formats=["PNG", "JPEG", "WEBP"]) as img:
                    if img.width * img.height > 8_000_000:
                        raise ValueError
                    if field == "app_icon" and (img.width != img.height or img.width < 512):
                        self.add_error(field, "Choose a square app icon of at least 512 x 512 pixels.")
                        continue
                    bound = {"logo": 320, "favicon": 128, "app_icon": 512}[field]
                    img.thumbnail((bound, bound))
                    output = BytesIO()
                    img.convert("RGBA").save(output, "PNG")
                    data[field] = output.getvalue()
            except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
                self.add_error(field, "Choose one supported image within the size limit, or select Remove.")
        return data


class Messaging(forms.Form):
    support_email = forms.EmailField(required=False, label="Public support email", help_text="Shown on Contact Us and saved on new receipts.")
    sender_name = forms.RegexField(r"^[^\r\n]+$", max_length=60, required=False, label="Email sender name")
    whatsapp_phone_id = forms.RegexField(r"^[0-9]{5,32}$", required=False, label="WhatsApp Business phone number ID", help_text="Used to check the business profile connection.")


class Measurement(forms.Form):
    verification = forms.RegexField(r"^[A-Za-z0-9_-]{1,128}$", required=False, label="Search Console verification token", help_text="Enter the content value of the HTML verification tag.")
    analytics_property = forms.RegexField(r"^[0-9]{1,24}$", required=False, label="Google Analytics property ID", help_text="Opens the property’s traffic reports.")
    container = forms.RegexField(r"^GTM-[A-Z0-9]{3,24}$", required=False, label="Tag Manager web container ID")
    tracking_enabled = forms.BooleanField(required=False, label="Enable opt-in audience measurement",
        help_text="Counts consenting visits to Home, Pricing and Guides. Configure a directory_page_view custom event in the container.")

    def clean(self):
        data = super().clean()
        if data.get("tracking_enabled") and not data.get("container"):
            self.add_error("container", "Enter a container ID before enabling measurement.")
        return data


class MediaUploads(forms.Form):
    individual_photos = forms.BooleanField(required=False, label="Main and portfolio photos")
    individual_videos = forms.BooleanField(required=False, label="Introduction videos")
    agency_photos = forms.BooleanField(required=False, label="Main and portfolio photos")
    agency_videos = forms.BooleanField(required=False, label="Introduction videos")


class ApprovedAddress(forms.Form):
    email = forms.EmailField(label="Approve a work email", widget=forms.EmailInput(attrs={"placeholder": "name@company.com"}))

    def clean_email(self):
        from .staff_access import eligible_email

        email = self.cleaned_data["email"].lower()
        if not eligible_email(email):
            raise forms.ValidationError("Choose an address at one of the accepted work domains.")
        if email in settings.ADMIN_INVITE_EMAILS:
            raise forms.ValidationError("This address is already approved by deployment configuration.")
        return email


SECTIONS = {
    "appearance": ("Brand identity", Appearance),
    "messaging": ("Email & WhatsApp", Messaging),
    "media": ("Media uploads", MediaUploads),
    "measurement": ("Traffic & search", Measurement),
    "access": ("Staff & sign-in", None),
    "payments": ("Payments & markets", None),
    "operations": ("Moderation & notices", None),
}


def platform_name():
    return PlatformSettings.objects.filter(pk=1).values_list("brand_name", flat=True).first() or settings.APP_NAME


def sender_address():
    identity = PlatformSettings.objects.filter(pk=1).values("sender_name", "brand_name").first() or {}
    name = identity.get("sender_name") or identity.get("brand_name")
    return formataddr((name, parseaddr(settings.DEFAULT_FROM_EMAIL)[1])) if name else settings.DEFAULT_FROM_EMAIL


@require_http_methods(["GET", "POST"])
def workspace(request, site, section="appearance"):
    from .staff_access import accepted_domains, eligible_email

    if section not in SECTIONS:
        raise Http404
    if section == "media" and not request.user.is_superuser:
        raise Http404
    label, form_type = SECTIONS[section]
    record = PlatformSettings.objects.filter(pk=1).first() or PlatformSettings(pk=1)
    checking = request.method == "POST" and "check" in request.POST and section in {"measurement", "messaging"}
    feedback = ""
    if checking:
        if section == "messaging" and request.POST["check"] == "smtp":
            if settings.PRIVATE_STAGING:
                feedback = "Private staging captures messages in temporary storage. SMTP is disabled."
            elif settings.EMAIL_HOST:
                try:
                    with get_connection(timeout=6):
                        feedback = "SMTP connection opened successfully."
                except OSError:
                    feedback = "SMTP connection failed. Check the host, credentials and TLS settings."
            else:
                feedback = "Email is using local console delivery. Configure SMTP to test a mail server."
        else:
            feedback = check_connection(section, record)
    address_form = None
    addresses = []
    if section == "access":
        address_form = ApprovedAddress(request.POST if request.method == "POST" and "approve" in request.POST else None)
        if request.method == "POST" and "remove" in request.POST:
            ApprovedStaffEmail.objects.filter(email=request.POST["remove"]).delete()
            messages.success(request, "Address removed from invitation approvals.")
            return redirect("admin:settings-section", section=section)
        if address_form.is_valid():
            ApprovedStaffEmail.objects.get_or_create(email=address_form.cleaned_data["email"])
            messages.success(request, "Work address approved for invitation.")
            return redirect("admin:settings-section", section=section)
        addresses = ApprovedStaffEmail.objects.order_by("email")
    form = None
    if form_type:
        initial = {k: getattr(record, k, "") for k in form_type.base_fields if k not in {"logo", "favicon", "app_icon"}}
        if request.method == "POST" and not checking:
            form = form_type(request.POST, request.FILES, initial=initial, label_suffix="")
        else:
            form = form_type(initial=initial, label_suffix="")
    if form:
        placeholders = {
            "sender_name": record.brand_name or settings.APP_NAME,
            "support_email": "support@company.com",
            "whatsapp_phone_id": "123456789012345",
            "verification": "Google verification token",
            "analytics_property": "123456789",
            "container": "GTM-XXXXXXX",
        }
        for key in form.fields.keys() & placeholders.keys():
            form.fields[key].widget.attrs["placeholder"] = placeholders[key]
    if form is not None and form.is_bound and form.is_valid():
        updates = {}
        for key, value in form.cleaned_data.items():
            if key.startswith("remove_"):
                if value:
                    updates[key.removeprefix("remove_")] = b""
            elif key not in {"logo", "favicon", "app_icon"} or value:
                updates[key] = value
        with transaction.atomic():
            PlatformSettings.objects.update_or_create(pk=1, defaults=updates)
        messages.success(request, f"{label} settings saved.")
        return redirect("admin:settings-section", section=section)
    return render(request, "admin/platform_settings.html", {
        **site.each_context(request), "title": "Settings", "sections": SECTIONS.items(), "section": section,
        "feedback": feedback, "label": label, "form": form, "record": record, "domains": sorted(accepted_domains()),
        "address_form": address_form, "addresses": addresses, "brand_name": record.brand_name or settings.APP_NAME,
        "default_brand_name": settings.APP_NAME, "deployment_url": settings.APP_BASE_URL,
        "operator_addresses": sorted(email for email in settings.ADMIN_INVITE_EMAILS if eligible_email(email)),
        "wa_credentials": bool(settings.WHATSAPP_ACCESS_TOKEN), "ga_credentials": bool(settings.GA_REPORT_ACCESS_TOKEN),
        "smtp": settings.EMAIL_HOST, "from_email": settings.DEFAULT_FROM_EMAIL,
        "private_staging": settings.PRIVATE_STAGING,
        "google": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
    })


def brand_settings():
    return PlatformSettings.objects.filter(pk=1).annotate(
        logo_size=Length("logo"), favicon_size=Length("favicon"), app_icon_size=Length("app_icon"),
    ).values("operator_name", "privacy_email", "brand_name", "short_name", "tagline", "description", "app_icon_size", "primary_color", "dark_accent", "support_email", "verification", "container",
             "tracking_enabled", "logo_size", "favicon_size").first() or {}


@require_GET
def public_brand(request):
    brand = brand_settings()
    return JsonResponse({
        "name": brand.get("brand_name", ""), "shortName": brand.get("short_name", ""),
        "operator": brand.get("operator_name", ""), "privacyEmail": brand.get("privacy_email", ""),
        "description": brand.get("description", ""), "tagline": brand.get("tagline", ""),
        "primary": brand.get("primary_color", ""), "verification": brand.get("verification", ""),
        "darkAccent": brand.get("dark_accent", ""), "supportEmail": brand.get("support_email", ""),
        "measurement": bool(brand.get("container") and brand.get("tracking_enabled")),
        **{key: reverse("brand-asset", args=[key]) if brand.get(f"{key}_size") else "" for key in ("logo", "favicon", "app_icon")},
    })


@require_GET
def asset(request, kind):
    if kind not in {"logo", "favicon", "app_icon", "app-icon-192"}:
        raise Http404
    content = PlatformSettings.objects.filter(pk=1).values_list("app_icon" if kind == "app-icon-192" else kind, flat=True).first()
    if not content:
        raise Http404
    if kind == "app-icon-192":
        with Image.open(BytesIO(bytes(content))) as img:
            output = BytesIO()
            img.resize((192, 192), Image.Resampling.LANCZOS).save(output, "PNG")
            content = output.getvalue()
    return HttpResponse(bytes(content), content_type="image/png")


@require_GET
@xframe_options_sameorigin
def measurement_frame(request, page):
    if page not in {"home", "pricing", "guides"}:
        raise Http404
    container = PlatformSettings.objects.filter(pk=1, tracking_enabled=True).values_list("container", flat=True).first()
    if not container:
        raise Http404
    response = render(request, "measurement_frame.html", {"container": container, "page": page})
    response["Referrer-Policy"] = "no-referrer"
    response["Content-Security-Policy"] = "sandbox allow-scripts; frame-ancestors 'self'; base-uri 'none'; form-action 'none'"
    return response
