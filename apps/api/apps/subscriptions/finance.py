from base64 import b64encode
from datetime import date as calendar_date
from datetime import timedelta
from io import BytesIO

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from PIL import Image, UnidentifiedImageError

from apps.locations.models import AgencyCapacityRequest, MassageAgency
from apps.profiles.models import Profile

from . import reminders
from .daraja import (
    callback_origin,
    configured_provider,
    configured_sandbox,
    live_enabled,
    sandbox_enabled,
)
from .manual_payment import ManualMembershipPaymentForm
from .models import (
    BillingConfiguration,
    DarajaSandboxPayment,
    MembershipPlan,
    MembershipReceipt,
    OfflinePaymentSubmission,
    PaymentNotice,
    Subscription,
)
from .push import delivery_key


class CollectionSettings(forms.ModelForm):
    logo_method = forms.ChoiceField(label="Provider icon", required=False, choices=[
        ("", "Select to change an icon"), ("method", "M-Pesa Till"), ("paybill", "Bank PayBill"),
        ("absa", "Absa transfer"), ("stk", "STK Push"), ("offline", "Offline"),
    ])
    logo = forms.FileField(required=False, label="Official logo (PNG, JPEG or WebP, up to 80 KB)")
    reset = forms.BooleanField(required=False, label="Restore default icon for selected method")

    class Meta:
        model = BillingConfiguration
        fields = ["support_whatsapp", "offline_instructions", "offline_enabled", "stk_enabled", "live_stk_enabled"]
        labels = {
            "support_whatsapp": "WhatsApp support number (international format, including +)",
            "offline_instructions": "Offline payment instructions shown to customers",
            "offline_enabled": "Accept offline references",
            "live_stk_enabled": "Enable live M-Pesa Express PayBill collection",
            "stk_enabled": "Enable STK Push for eligible sandbox accounts",
        }
        widgets = {"offline_instructions": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, section=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields.pop("stk_enabled" if settings.APP_ENV == "production" else "live_stk_enabled")

        if section:
            groups = {"support": ["support_whatsapp"], "offline": ["offline_instructions", "offline_enabled"],
                      "daraja": ["stk_enabled", "live_stk_enabled"],
                      "icons": ["logo_method", "logo", "reset"]}
            for field in list(self.fields):
                if field not in groups[section]:
                    self.fields.pop(field)

    def clean(self):
        data = super().clean()
        if data.get("offline_enabled") and not data.get("offline_instructions"):
            self.add_error("offline_instructions", "Enter a payment destination and instructions.")
        if data.get("stk_enabled") and not (sandbox_enabled() and callback_origin() and configured_sandbox()):
            self.add_error("stk_enabled", "Connect the Daraja sandbox and callback first.")
        if data.get("live_stk_enabled") and not (live_enabled() and configured_provider()):
            self.add_error("live_stk_enabled", "Configure the production credentials and callback first.")
        image = data.get("logo")
        if (image or data.get("reset")) and not data.get("logo_method"):
            self.add_error("logo_method", "Choose the icon to update.")
        if image:
            try:
                if image.size > 80000 or data.get("reset"):
                    raise ValueError
                with Image.open(image, formats=["PNG", "JPEG", "WEBP"]) as source:
                    if source.width * source.height > 2000000:
                        raise ValueError
                    source.thumbnail((96, 96))
                    buf = BytesIO()
                    source.convert("RGBA").save(buf, "PNG")
                    data["logo"] = "data:image/png;base64," + b64encode(buf.getvalue()).decode()
            except (OSError, ValueError, Image.DecompressionBombError, UnidentifiedImageError):
                self.add_error("logo", "Choose a valid logo under 80 KB or reset the icon.")
        return data

    @transaction.atomic
    def store(self):
        record, _ = BillingConfiguration.objects.select_for_update().get_or_create(pk=1)
        for field in self.Meta.fields:
            if field in self.cleaned_data and (field != "support_whatsapp" or field in self.data):
                setattr(record, field, self.cleaned_data[field])
        key = self.cleaned_data.get("logo_method")
        if self.cleaned_data.get("reset"):
            record.method_icons.pop(key, None)
        elif self.cleaned_data.get("logo"):
            record.method_icons[key] = self.cleaned_data["logo"]
        record.save()


@transaction.atomic
def decide(data):
    now = timezone.now()
    owner_id = get_object_or_404(OfflinePaymentSubmission, pk=data.get("payment")).owner_id
    get_user_model().objects.select_for_update().get(pk=owner_id)
    if data["action"] == "reopen":
        BillingConfiguration.objects.select_for_update().filter(pk=1).first()
        item = get_object_or_404(OfflinePaymentSubmission.objects.select_for_update(), pk=data["payment"],
                                 owner_id=owner_id, reference=data.get("reference"), rejected_at__isnull=False)
        reason = data.get("reason", "").strip()
        if not reason or len(reason) > 200:
            raise ValidationError("Explain the correction.")
        if (MembershipReceipt.objects.filter(Q(reference__iexact=item.reference) |
                Q(subscription__owner_id=owner_id, paid_at__gte=item.submitted_at)).exists()
                or AgencyCapacityRequest.objects.filter(payment_reference__iexact=item.reference).exists()
                or OfflinePaymentSubmission.with_receipt_status().filter(rejected_at__isnull=True).filter(
                    Q(reference__iexact=item.reference) | Q(owner_id=owner_id, confirmed=False)).exists()
                or DarajaSandboxPayment.unresolved(owner_id).exists()):
            raise ValidationError("A receipt or another submission needs checking before reopening.")
        item.rejected_at = None
        item.rejection_reason = ""
        item.save(update_fields=["rejected_at", "rejection_reason"])
        PaymentNotice.objects.create(owner_id=owner_id, event=f"reopen-{item.pk}-{now.isoformat()}",
                                     title="Payment back under review", message=reason)
        return "Returned to verification. No membership was issued."
    payment = get_object_or_404(
        OfflinePaymentSubmission.with_receipt_status().select_for_update(of=("self",)),
        pk=data["payment"], reference=data.get("reference"), confirmed=False, rejected_at__isnull=True,
    )
    if data["action"] == "reject":
        reason = data.get("reason", "").strip()
        if not reason or len(reason) > 200:
            raise ValidationError("Enter a reason of up to 200 characters for the customer.")
        payment.rejection_reason = reason
        payment.rejected_at = now
        payment.save(update_fields=["rejected_at", "rejection_reason"])
        PaymentNotice.objects.create(owner_id=owner_id, event=f"rejection-{payment.pk}-{now.isoformat()}",
                                     title="Payment reference declined", message=reason)
        return "Submission rejected. The customer can submit a new reference."
    if not payment.rate_id or data.get("matched") != "on":
        raise ValidationError("Match the transaction to your statement before confirming.")
    rate = payment.rate
    agency = rate.plan.audience == "organisation"
    country = rate.country_id
    start = credit = None
    if agency:
        studio = get_object_or_404(MassageAgency.objects.select_for_update(of=("self",)),
                                   owner_id=owner_id, city__region__country_id=country)
        start = Subscription.objects.filter(
            owner_id=owner_id, country_id=country, plan__audience="organisation", status="active", ends_at__gt=now
        ).order_by("-ends_at").values_list("ends_at", flat=True).first() or now
    else:
        profile = get_object_or_404(Profile.objects.available().select_for_update(of=("self",)).exclude(
            moderation_status=Profile.Moderation.RESTRICTED), owner_id=owner_id, city__region__country_id=country)
        credit = profile.publication_override_ends_at if profile.has_publication_override(now) else None
    form = ManualMembershipPaymentForm(
        country, now, {"reference": payment.reference, "rate": rate.pk, "amount": data.get("amount"),
                       "paid_at": data.get("paid_at")}, owner_id=owner_id, audience=rate.plan.audience,
    )
    if not form.is_valid():
        raise ValidationError([msg for errors in form.errors.values() for msg in errors])
    if form.cleaned_data["rate"].duration_days != payment.term_days:
        raise ValidationError("The plan duration has changed. Check the submitted terms.")
    receipt = form.record(owner_id, starts_at=start, credit_until=credit)
    if agency:
        studio.instructions_requested_at = None
        studio.save(update_fields=["instructions_requested_at"])
    elif profile.publication_payment_override:
        profile.publication_payment_override = False
        profile.publication_override_ends_at = None
        profile.save(update_fields=["publication_payment_override", "publication_override_ends_at", "updated_at"])
    return f"Payment verified. Receipt #{receipt.pk} issued."


def listing_target(owner, plan):
    if owner is None:
        return ("Agency" if plan and plan.audience == "organisation" else "Individual", "Deleted account", "")
    agency = plan and plan.audience == "organisation"
    if plan:
        listing = getattr(owner, "massageagency" if agency else "profile", None)
    else:
        profile = getattr(owner, "profile", None)
        studio = getattr(owner, "massageagency", None)
        listing = (profile or studio) if not (profile and studio) else None
        agency = bool(studio)
    if listing:
        route = "admin:locations_massageagency_change" if agency else "admin:profiles_profile_change"
        return ("Agency" if agency else "Individual", (listing.name if agency else listing.display_name) or owner.email,
                reverse(route, args=[listing.pk]))
    return "Account", owner.email, reverse("admin:accounts_user_change", args=[owner.pk])


@require_http_methods(["GET", "POST"])
def finance(request, site):
    from config.staff_access import console_role
    if console_role(request.user) not in {"admin", "finance"}:
        raise PermissionDenied
    if request.GET.get("tab") == "revenue":
        from .revenue import report
        return report(request, site)
    if request.GET.get("tab") == "documents":
        from .tax_records import register
        return register(request, site)
    config = BillingConfiguration.objects.filter(pk=1).first() or BillingConfiguration()
    if request.method == "POST":
        action = request.POST.get("action")
        if action in {"recheck", "no-debit"}:
            from .daraja import (
                DarajaError,
                activate_confirmed,
                finish_attempt,
                reconcile_payment,
            )

            attempt = get_object_or_404(DarajaSandboxPayment.current_environment(),
                                        pk=request.POST.get("attempt"), status="review")
            now = timezone.now()
            available = DarajaSandboxPayment.objects.filter(pk=attempt.pk, status="review").filter(
                Q(next_check_at=None) | Q(next_check_at__lte=now)
            )
            if action == "no-debit" and request.POST.get("matched") == "on":
                with transaction.atomic():
                    locked = available.select_for_update().first()
                    if locked and finish_attempt(locked, "failed", expected="review", closed_by=request.user):
                        messages.success(request, "Closed after statement verification.")
                    else:
                        messages.error(request, "A debit was confirmed or a check is in progress. This attempt remains open.")
            elif action == "recheck" and attempt.provider_confirmed_at:
                activate_confirmed(attempt, recheck=True)
                attempt.refresh_from_db()
                if attempt.receipt_id:
                    messages.success(request, "Membership activated. Receipt issued.")
                else:
                    messages.error(request, "Activation is still blocked. Check the listing and receipt history.")
            elif action == "recheck" and attempt.checkout_id and (provider := configured_provider()):
                lease = now + timedelta(seconds=90)
                if not available.update(next_check_at=lease, checked_at=now, check_count=F("check_count") + 1):
                    messages.error(request, "A check is already in progress. Refresh the table.")
                    return redirect(reverse("admin:finance") + "?tab=stk")
                try:
                    reconcile_payment(attempt, provider, recheck=True)
                    attempt.refresh_from_db()
                    messages.info(request, f"Provider check: {attempt.get_status_display()}.")
                except DarajaError as error:
                    messages.error(request, str(error))
                finally:
                    DarajaSandboxPayment.objects.filter(pk=attempt.pk, status="review", next_check_at=lease).update(next_check_at=None)
            else:
                messages.error(request, "Check the statement or provider connection.")
            return redirect(reverse("admin:finance") + "?tab=stk")
        if action == "remind":
            try:
                if request.POST.get("reviewed") != "on":
                    raise ValidationError("Confirm the reminder preview.")
                count = reminders.send_reminders(request.POST.getlist("recipients"))
                messages.success(request, f"{count} reminders added to member inboxes. Ineligible or recent recipients skipped.")
            except ValidationError as error:
                messages.error(request, " ".join(error.messages))
            return redirect(reverse("admin:finance") + "?tab=unpaid")
        if action in {"confirm", "reject", "reopen"}:
            try:
                messages.success(request, decide(request.POST))
            except ValidationError as error:
                messages.error(request, " ".join(error.messages))
            return redirect(request.get_full_path())
        if action == "save":
            form = CollectionSettings(request.POST, request.FILES, instance=config)
            if form.is_valid():
                form.store()
                messages.success(request, "Checkout settings saved.")
                return redirect("admin:finance")
            for errors in form.errors.values():
                messages.error(request, " ".join(errors))
    tab = request.GET.get("tab", "payments")
    submissions = OfflinePaymentSubmission.with_receipt_status()
    prompts = DarajaSandboxPayment.current_environment()
    pending = submissions.filter(confirmed=False, rejected_at__isnull=True)
    now = timezone.now()
    cutoff = now - timedelta(hours=72)
    if tab == "unpaid":
        entries = reminders.queue()
        filters = {"ready": Q(last_sent__isnull=True) | Q(last_sent__lte=cutoff), "recent": Q(last_sent__gt=cutoff)}
        date, reference, plan = "owner__date_joined", "", "rate__plan"
    elif tab == "stk":
        entries = prompts.select_related("owner__profile", "owner__massageagency", "plan")
        filters = {"pending": Q(status__in=["starting", "pending"]), "confirmed": Q(status="confirmed"),
                   "review": Q(status="review"), "failed": Q(status="failed")}
        date, reference, plan = "created_at", "checkout_id", "plan"
    else:
        tab = "payments"
        entries = submissions.select_related("owner__profile", "owner__massageagency", "rate__plan")
        filters = {"pending": Q(confirmed=False, rejected_at__isnull=True), "confirmed": Q(confirmed=True),
                   "rejected": Q(rejected_at__isnull=False)}
        date, reference, plan = "submitted_at", "reference", "rate__plan"
    audience = request.GET.get("audience", "")
    if audience in MembershipPlan.Audience.values:
        entries = entries.filter(**{plan + "__audience": audience})
    tier = request.GET.get("tier", "")
    if tier:
        entries = entries.filter(**{plan + "__slug": tier})
    channel = request.GET.get("channel", "")
    if tab == "payments":
        channels = {"absa": ~Q(absa_account=""), "till": Q(paybill_account="", offline_instructions="", absa_account=""),
                    "paybill": ~Q(paybill_account=""), "offline": ~Q(offline_instructions="")}
        if channel in channels:
            entries = entries.filter(channels[channel])
    for key, suffix in (("start", "gte"), ("end", "lte")):
        if request.GET.get(key):
            try:
                entries = entries.filter(**{date+"__date__"+suffix: calendar_date.fromisoformat(request.GET[key])})
            except ValueError:
                messages.error(request, "Choose a valid calendar date.")
                entries = entries.none()
    state = request.GET.get("state", "all")
    if state in filters:
        entries = entries.filter(filters[state])
    else:
        state = "all"
    query = request.GET.get("q", "").strip()[:100]
    if request.GET.get("start") and request.GET.get("end") and request.GET["start"] > request.GET["end"]:
        messages.error(request, "Choose an end date on or after the start date.")
        entries = entries.none()
    if query:
        match = Q(owner__email__icontains=query) | Q(**{plan+"__name__icontains": query})
        if reference:
            match |= Q(plan_name__icontains=query) | Q(**{reference+"__icontains": query})
        match |= Q(**{plan+"__audience": "organisation"}, owner__massageagency__name__icontains=query)
        match |= Q(**{plan+"__audience": "individual"}, owner__profile__display_name__icontains=query)
        if tab == "payments":
            match |= Q(till_number__icontains=query)
        entries = entries.filter(match)
    order = request.GET.get("order", "")
    order_field = {"oldest": date, "highest": "-amount", "lowest": "amount"}.get(order, "-"+date)
    if tab == "unpaid" and order_field.endswith("amount"):
        order_field = "-"+date
    rows = Paginator(entries.order_by(order_field, "-pk"), 50).get_page(request.GET.get("page"))
    receipts_by_ref = dict(MembershipReceipt.objects.filter(
        reference__in=[item.reference for item in rows if tab == "payments" and item.confirmed]
    ).values_list("reference", "pk"))
    for row in rows:
        if tab == "unpaid":
            row.recorded_at = row.owner.date_joined
            row.amount = row.rate.price_at(now)
            row.term_days = row.rate.duration_days
            row.token = reminders.selection(row)
            row.cooldown = row.last_sent and row.last_sent > cutoff
        else:
            row.recorded_at = getattr(row, date)
        selected = row.plan if tab == "stk" else row.rate.plan if row.rate_id else None
        row.package = selected
        row.label = selected.name if tab == "unpaid" else row.plan_name
        row.kind, row.listing, row.target = listing_target(row.owner, selected)
        if tab == "payments":
            row.receipt_id = receipts_by_ref.get(row.reference) if row.confirmed else None
            row.status = "confirmed" if row.confirmed else "rejected" if row.rejected_at else "pending"
    now = timezone.now()
    from .readiness import payment_health

    return render(request, "admin/finance.html", {
        "health": payment_health(config) if tab == "stk" else None,
        **site.each_context(request), "title": "Finance centre", "zone": "EAT", "config": config,
        "tiers": MembershipPlan.objects.all(), "push_ready": bool(delivery_key()),
        "unpaid_count": reminders.unpaid().count(), "reminder_message": reminders.MESSAGE.replace("{plan}", "selected"),
        "tab": tab, "review": prompts.filter(status="review").count(), "live": settings.APP_ENV == "production",
        "q": query, "state": state, "pending": pending.count(),
        "active": Subscription.objects.filter(status="active", starts_at__lte=now, ends_at__gt=now).count(),
        "quotes": AgencyCapacityRequest.objects.filter(status__in=["requested", "accepted"]).count(),
        "rows": rows,
    })
