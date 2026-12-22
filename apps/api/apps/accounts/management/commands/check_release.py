"""Pre-opening checks. This command never opens a market or contacts a provider."""
import io
import json
from urllib.parse import urlsplit

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from apps.accounts import readiness
from apps.accounts.release import data_issues, safety_issues, staff_issues
from apps.subscriptions.push import delivery_key
from apps.subscriptions.readiness import payment_health


def configuration():
    issues = []
    if settings.APP_ENV != "production" or settings.DEBUG:
        issues.append("development-environment")
    if connection.vendor != "postgresql":
        issues.append("postgresql-required")
    if not settings.REDIS_URL:
        issues.append("shared-redis")
    origin = urlsplit(settings.APP_BASE_URL)
    if origin.scheme != "https" or not settings.SESSION_COOKIE_SECURE or not settings.CSRF_COOKIE_SECURE:
        issues.append("secure-origin")
    if not settings.CONSOLE_HOST or settings.CONSOLE_HOST == origin.hostname or not settings.CONSOLE_MFA:
        issues.append("isolated-console-mfa")
    if (
        settings.PRIVATE_STAGING
        or settings.EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend"
        or not settings.EMAIL_HOST or settings.EMAIL_HOST.endswith((".test", ".invalid"))
        or not settings.EMAIL_USE_TLS or not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD
        or settings.DEFAULT_FROM_EMAIL.endswith((".test", ".invalid"))
    ):
        issues.append("outbound-email")
    if not delivery_key():
        issues.append("push-configuration")
    if not settings.MEDIA_SCAN_REQUIRED or not settings.MEDIA_SCANNER_HOST:
        issues.append("scanner-configuration")
    return issues


def migrations():
    executor = MigrationExecutor(connection)
    executor.loader.check_consistent_history(connection)
    if executor.migration_plan(executor.loader.graph.leaf_nodes()):
        return ["pending-migrations"]
    return []


def finance(require_stk):
    status = payment_health()
    issues = []
    if status["problems"] or status["activation"] or status["review"]:
        issues.append("payment-reconciliation")
    if not status["manual"] and not status["checkout"]:
        issues.append("checkout-unavailable")
    if require_stk and (status["mode"] != "live" or not status["checkout"]):
        issues.append("live-express-unavailable")
    return issues


def media(command):
    try:
        call_command(command, stdout=io.StringIO(), stderr=io.StringIO())
    except CommandError:
        return ["media-integrity" if command == "check_private_media" else "scanner-or-quarantine"]
    return []


def recent_media(key):
    from django.apps import apps
    from django.core.cache import cache
    from django.utils import timezone

    from apps.profiles.models import MediaScan
    from apps.profiles.private_media import MODELS
    from apps.profiles.scanning import FRESH

    if cache.get(readiness.PENDING):
        return ["media-running"]
    result = readiness.media_snapshot()
    if not result:
        return ["media-unchecked"]
    if key == "scanning" and not result[key]:
        if timezone.now() - result["signature"] > FRESH or MediaScan.objects.exclude(state="clean").exists():
            return ["scanner-or-quarantine"]
        for label in MODELS:
            model = apps.get_model(label)
            scanned = MediaScan.objects.filter(model_name=model._meta.model_name).values("object_id")
            if model.objects.exclude(pk__in=scanned).exists():
                return ["scanner-or-quarantine"]
    return result[key]


def assess(require_stk=False, *, quick=False):
    checks = {
        "identity": readiness.identity_issues,
        "configuration": configuration,
        "migrations": migrations,
        "data": data_issues,
        "staff": staff_issues,
        "safeguarding": safety_issues,
        "finance": lambda: finance(require_stk),
        "operations": readiness.operations_issues,
        "storage": lambda: recent_media("storage") if quick else media("check_private_media"),
        "scanning": lambda: recent_media("scanning") if quick else media("scan_private_media"),
        "reviews": readiness.review_issues,
    }
    results = {}
    for name, check in checks.items():
        try:
            results[name] = check()
        except Exception:  # A failed dependency cannot pass or leak runtime configuration.
            results[name] = [name + "-check-unavailable"]
    return {
        "status": "blocked" if any(results.values()) else "manual-review-required",
        "checks": results,
        "manual_review": [
            "exact-release-ci", "provider-and-device-rehearsals", "restore-and-alert-drill",
            "capacity-and-security-review", "safeguarding-and-retention-signoff", "release-authorization",
        ],
    }


class Command(BaseCommand):
    help = "Pre-opening checks. Read-only by default. Exit zero still requires manual sign-off."

    def add_arguments(self, parser):
        parser.add_argument("--require-stk", action="store_true", help="Require configured live M-Pesa Express.")

    def handle(self, *args, **options):
        result = assess(options["require_stk"])
        self.stdout.write(json.dumps(result, sort_keys=True))
        if result["status"] == "blocked":
            raise CommandError("Pre-opening checks require attention.")
