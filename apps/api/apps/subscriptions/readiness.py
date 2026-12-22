"""Read-only local readiness checks. Never initiate a provider request."""
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db.models import F, Q
from django.utils import timezone

from .daraja import callback_origin, configured_provider, live_enabled, sandbox_enabled
from .models import BillingConfiguration, DarajaSandboxPayment, OfflinePaymentSubmission


def payment_health(config=None):
    config = config or BillingConfiguration.objects.filter(pk=1).first() or BillingConfiguration()
    live = settings.APP_ENV == "production"
    enabled = live_enabled() if live else sandbox_enabled()
    switched = config.live_stk_enabled if live else config.stk_enabled
    provider = configured_provider() if enabled else None
    configured = bool(provider and callback_origin())
    attempts = DarajaSandboxPayment.current_environment()
    open_attempts = attempts.filter(status__in=["starting", "pending", "review"])
    now = timezone.now()
    mode = "live" if live else "sandbox"
    heartbeat = cache.get("payments:poller:" + mode) if enabled else None
    late = open_attempts.filter(
        Q(status="starting", created_at__lt=now - timedelta(minutes=2))
        | Q(status="pending", next_check_at__lt=now - timedelta(minutes=2))
        | Q(status="pending", next_check_at=None)
    ).count()
    mismatch = attempts.filter(status="confirmed").filter(
        Q(receipt=None) | ~Q(receipt__amount=F("amount")) | ~Q(receipt__term_days=F("term_days"))
        | ~Q(receipt__subscription__owner_id=F("owner_id")) | ~Q(receipt__subscription__plan_id=F("plan_id"))
        | ~Q(receipt__currency="KES")
    ).count() + attempts.exclude(status="confirmed").filter(receipt__isnull=False).count()
    problems = []
    if switched and not configured:
        problems.append("Express is selected but its server configuration is incomplete.")
    if open_attempts.exists() and not configured:
        problems.append("Unresolved prompts need a provider connection.")
    if provider and open_attempts.exclude(shortcode="").exclude(shortcode=str(provider.shortcode)).exists():
        problems.append("Some prompts belong to another shortcode.")
    if (switched or open_attempts.exists()) and not heartbeat:
        problems.append("No reconciliation heartbeat in the last three minutes.")
    if late:
        problems.append(f"Overdue prompts · {late}")
    if mismatch:
        problems.append(f"Receipt mismatches · {mismatch}")
    manual = OfflinePaymentSubmission.with_receipt_status().filter(
        confirmed=False, rejected_at=None, submitted_at__lt=now - timedelta(hours=24),
    ).count()
    if manual:
        problems.append(f"Manual references waiting over 24 hours · {manual}")
    return {
        "mode": mode, "configured": configured, "heartbeat": heartbeat,
        "checkout": switched and configured, "problems": problems,
        "activation": open_attempts.filter(provider_confirmed_at__isnull=False).count(),
        "review": open_attempts.filter(status="review").count(),
        "manual": any((config.absa_enabled and config.absa_account and config.absa_beneficiary,
                       config.mpesa_enabled and config.mpesa_till, config.paybill_enabled and config.paybill_number
                       and config.paybill_account, config.offline_enabled and config.offline_instructions)),
    }
