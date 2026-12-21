from datetime import timedelta

from celery import shared_task
from django.db.models import Exists, F, Q
from django.utils import timezone

from .models import Subscription
from .push import dispatch as dispatch
from .terms import membership_window


@shared_task
def expire_memberships():
    now = timezone.now()
    Subscription.objects.filter(
        status=Subscription.Status.ACTIVE,
        ends_at__lte=now,
    ).update(status=Subscription.Status.EXPIRED, updated_at=now)


@shared_task
def remind_expiring_listings():
    from apps.announcements.models import ListingExpiryNotice
    from apps.profiles.models import Profile

    now = timezone.now()
    cutoff = now + timedelta(days=3)
    ending_membership = Profile.objects.active_memberships(now).filter(ends_at__lte=cutoff)
    ending_override = Q(
        publication_payment_override=True,
        publication_override_ends_at__gt=now,
        publication_override_ends_at__lte=cutoff,
    )
    candidates = Profile.objects.published(at=now).filter(
        Q(Exists(ending_membership)) | ending_override,
    ).select_related("city__region")
    for profile in candidates.iterator():
        term, paid_end, _ = membership_window(profile.owner_id, profile.city.region.country_id, now)
        expires_at = paid_end if term else profile.publication_override_ends_at
        if expires_at and now < expires_at <= cutoff:
            ListingExpiryNotice.objects.get_or_create(profile=profile, expires_at=expires_at)


@shared_task
def check_daraja_sandbox_payments():
    from .daraja import (
        ATTEMPT_LIFETIME,
        CHECK_INTERVAL,
        DarajaError,
        configured_provider,
        finish_attempt,
        live_enabled,
        reconcile_payment,
        sandbox_enabled,
    )
    from .models import DarajaSandboxPayment

    if not (live_enabled() or sandbox_enabled()):
        return
    from django.core.cache import cache

    cache.set("payments:poller:" + ("sandbox" if sandbox_enabled() else "live"), timezone.now(), timeout=180)
    now = timezone.now()
    status = DarajaSandboxPayment.Status
    attempts = DarajaSandboxPayment.objects.filter(is_sandbox=sandbox_enabled())
    for stale in attempts.filter(status__in=[status.STARTING, status.PENDING],
                                 created_at__lt=now - ATTEMPT_LIFETIME)[:100]:
        finish_attempt(stale, "review", expected=stale.status)
    sandbox = configured_provider()
    if sandbox is None:
        return
    due = attempts.filter(status=status.PENDING, next_check_at__lte=now)
    for payment in due.order_by("next_check_at")[:10]:
        if due.filter(pk=payment.pk).update(next_check_at=now + CHECK_INTERVAL,
                                                checked_at=now, check_count=F("check_count") + 1):
            try:
                reconcile_payment(payment, sandbox)
            except DarajaError:
                continue
