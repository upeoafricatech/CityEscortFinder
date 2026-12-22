from datetime import timedelta
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Exists, F, OuterRef, Q, Subquery
from django.utils import timezone

from apps.accounts.models import ListingOnboarding
from apps.locations.models import AgencyCapacityRequest, MassageAgency
from apps.profiles.models import Profile

from .models import (
    BillingConfiguration,
    DarajaSandboxPayment,
    OfflinePaymentSubmission,
    PaymentNotice,
    PushDevice,
    Subscription,
)

MESSAGE = ("Complete payment for your {plan} plan to activate your membership so potential clients can see "
           "your listing and contact you. Having trouble paying? Contact our support team.")


def unpaid():
    now = timezone.now()
    profiles = Profile.objects.ready_for_publication().with_main_photo_review().filter(
        Q(main_photo_status__isnull=True) | Q(main_photo_status="approved"),
        city__region__country_id="KE", paused=False,
    ).exclude(Q(publication_payment_override=True) & (
        Q(publication_override_ends_at__isnull=True) | Q(publication_override_ends_at__gt=now)))
    agencies = MassageAgency.objects.filter(
        approved=True, publication_consent=True, city__listed_in_directory=True, city__region__country_id="KE",
    )
    draft = ListingOnboarding.objects.filter(
        owner__is_active=True, owner__is_staff=False, owner__is_superuser=False, owner__console_access_granted=False,
        owner__trashed_at__isnull=True, owner__email_verified_at__isnull=False,
        owner__adult_policy_acknowledged_at__isnull=False,
        country_id="KE", rate__country_id="KE", rate__country__currency="KES", rate__country__enabled=True,
        rate__country__listed_in_directory=True, rate__published=True, rate__archived=False,
        rate__amount__gt=0, rate__plan__published=True, rate__plan__archived=False, rate__plan__audience=F("kind"),
    ).filter(
        Q(kind="individual", owner_id__in=profiles.values("owner_id"), owner__massageagency__isnull=True)
        | Q(kind="organisation", owner_id__in=agencies.values("owner_id"), rate__duration_days=30)
    )
    owner = OuterRef("owner_id")
    return draft.filter(
        ~Exists(Subscription.objects.filter(owner_id=owner, country_id="KE", status="active", ends_at__gt=now)),
        ~Exists(OfflinePaymentSubmission.with_receipt_status().filter(
            owner_id=owner, confirmed=False, rejected_at__isnull=True)),
        ~Exists(DarajaSandboxPayment.current_environment().filter(owner_id=owner, status__in=["pending", "starting", "review"])),
        ~Exists(AgencyCapacityRequest.objects.filter(
            Q(draft_id=OuterRef("pk")) | Q(agency__owner_id=owner), status__in=["requested", "quoted", "accepted"])),
    )


def queue():
    recent = PaymentNotice.objects.filter(owner_id=OuterRef("owner_id"), reminder_rate__isnull=False).order_by("-created_at")
    return unpaid().select_related("owner__profile", "owner__massageagency", "rate__plan").annotate(
        last_sent=Subquery(recent.values("created_at")[:1]), delivery=Subquery(recent.values("push_status")[:1]),
        has_device=Exists(PushDevice.objects.filter(owner_id=OuterRef("owner_id"), session__expire_date__gt=timezone.now())),
    )


def payment_link(rate):
    return "/checkout?" + urlencode({"plan": rate.plan.slug, "country": rate.country_id, "days": rate.duration_days})


def selection(row):
    return signing.dumps([row.pk, str(row.owner_id), row.rate_id], salt="finance-reminder")


@transaction.atomic
def send_reminders(tokens):
    from .push import delivery_key, dispatch

    if not 1 <= len(tokens) <= 50:
        raise ValidationError("Select up to 50 listings.")
    try:
        chosen = {tuple(signing.loads(token, salt="finance-reminder", max_age=900)) for token in tokens}
    except signing.BadSignature as error:
        raise ValidationError("Refresh this list and select the listings again.") from error
    owners = get_user_model().objects.filter(pk__in=[item[1] for item in chosen])
    list(owners.order_by("pk").select_for_update().values_list("pk", flat=True))
    config = BillingConfiguration.objects.filter(pk=1).first()
    if not config or not (config.absa_enabled or config.mpesa_enabled or config.paybill_enabled or config.offline_enabled
                          or live_checkout(config)):
        raise ValidationError("Enable a collection method before sending reminders.")
    now = timezone.now()
    ready = bool(delivery_key())
    count = 0
    for row in queue().filter(pk__in=[item[0] for item in chosen]).select_for_update(of=("self",)):
        if (row.pk, str(row.owner_id), row.rate_id) not in chosen or (
                row.last_sent and row.last_sent > now - timedelta(hours=72)):
            continue
        if not (config.absa_enabled or config.mpesa_enabled or config.paybill_enabled or config.offline_enabled):
            if row.owner.email.endswith("@example.test") or row.rate.price_at(now) % 1:
                continue
        push = ready and row.has_device
        PaymentNotice.objects.create(
            owner_id=row.owner_id, event=f"reminder-{row.pk}-{now.isoformat()}",
            reminder_rate=row.rate, push_status="queued" if push else "inbox",
            title="Complete your membership payment", message=MESSAGE.format(plan=row.rate.plan.name),
        )
        count += 1
    if ready and count:
        transaction.on_commit(lambda: dispatch.delay(), robust=True)
    return count


def live_checkout(config):
    from .daraja import configured_provider, live_enabled

    return config.live_stk_enabled and live_enabled() and configured_provider() is not None
