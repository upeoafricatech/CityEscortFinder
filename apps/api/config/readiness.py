"""Staff-only launch checks. No provider requests or private file walks in HTTP requests."""
from datetime import datetime

from django.apps import apps
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.db.models import Count
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from apps.accounts import readiness
from apps.accounts.management.commands.check_release import assess
from apps.accounts.models import LaunchReview
from apps.accounts.tasks import queue_verification
from apps.profiles.models import ContentReport, MediaScan
from apps.profiles.private_media import MODELS

GROUPS = {
    "safeguarding": ("Safeguarding", "No open priority reports or assurance gaps detected.", "Reports", "profiles_contentreport_changelist"),
    "identity": ("Company identity", "Operator, support, privacy and sender details are set.", "Brand identity", "platform-settings"),
    "staff": ("Administrator access", "Staff access and administrator recovery checks passed.", "Staff", "staff-directory"),
    "configuration": ("App configuration", "Production configuration checks passed.", "Connections", "settings-section", "messaging"),
    "operations": ("Backups & monitoring", "The recovery monitor reported no issues.",),
    "scanning": ("Upload safety", "Scanner and quarantine checks passed.", "Upload settings", "settings-section", "media"),
    "storage": ("Private media", "File integrity check passed for the referenced private files.",),
    "finance": ("Payment readiness", "Checkout configuration and reconciliation checks passed.", "Finance", "finance"),
    "data": ("Data & markets", "No known test markers, already open markets or unlinked active terms.", "Countries", "locations_country_changelist"),
    "migrations": ("Database migrations", "The migration history is consistent and current.",),
}

ADVICE = {
    "operator-name": "Enter the registered operator.",
    "privacy-email": "Provide a working privacy address.",
    "support-email": "Set a public support address in Email & WhatsApp.",
    "sender-name": "Add the sender name in Email & WhatsApp.",
    "development-environment": "Use a separate production environment.",
    "postgresql-required": "Use PostgreSQL.",
    "shared-redis": "Configure shared Redis.",
    "secure-origin": "Verify HTTPS and secure cookies.",
    "isolated-console-mfa": "Isolate the console and require MFA.",
    "outbound-email": "Connect authenticated mail over TLS.",
    "push-configuration": "Configure web push.",
    "scanner-configuration": "Connect the private scanner.",
    "staff-access-review": "Review active staff access and MFA enrolment.",
    "administrator-recovery": "Enrol two eligible administrators with authenticators.",
    "test-data-present": "Keep test records local and use a clean database for launch.",
    "sandbox-records-present": "Keep sandbox transactions out of production.",
    "unlinked-active-terms": "Investigate memberships missing an account or plan.",
    "market-already-open": "An open market was detected. Rehearse on a separate closed environment.",
    "priority-reports-open": "Triage urgent reports and check affected listings immediately.",
    "profile-assurance-review": "Review individual age and identity checks.",
    "roster-assurance-review": "Review agency consent, age and identity evidence.",
    "payment-reconciliation": "Resolve outstanding reconciliation issues in Finance.",
    "checkout-unavailable": "Set up an authorized collection method.",
    "pending-migrations": "Apply pending migrations on the candidate database.",
    "media-integrity": "Reconcile storage with a consistent backup.",
    "scanner-or-quarantine": "Check antivirus updates and investigate quarantined files.",
    "media-running": "Verification queued or running. Refresh for results.",
    "media-unchecked": "Run media checks to verify this environment.",
    "monitor-missing": "No current heartbeat from the backup monitor. Verify the schedule and alert receiver.",
    "backup-attention": "Check the latest backup, storage space and backup destination.",
    "scan-attention": "Investigate scanner or quarantine alerts.",
    "delivery-attention": "Review notification delivery failures.",
    "monitor-attention": "Check the operator log for service, safety, payment or certificate warnings.",
}


def actions(request):
    post = request.POST
    if post.get("action") == "media":
        try:
            queued = queue_verification()
        except Exception:
            messages.error(request, "Could not queue media checks. Verify Redis and the worker, then retry.")
        else:
            messages.info(request, "Media verification queued." if queued else "Media verification is already running.")
        return redirect("admin:production-readiness")
    if post.get("action") not in {"confirm", "reopen"} or post.get("ack") != "yes":
        return HttpResponseBadRequest("Confirm the decision first.")
    try:
        readiness.record_review(request.user, post.get("topic"), post.get("revision"),
                                post.get("digest"), post["action"] == "confirm")
    except (IntegrityError, ValidationError):
        messages.error(request, "This review is out of date. Check the latest details and try again.")
    else:
        messages.success(request, "Review recorded." if post["action"] == "confirm" else "Review reopened.")
    return redirect(reverse("admin:production-readiness") + "?tab=reviews")


def signals(now):
    try:
        pulse = cache.get(readiness.HEARTBEAT)
        media = readiness.media_snapshot()
        running = cache.get(readiness.PENDING)
        if pulse and 0 <= now.timestamp() - pulse["at"] < 180:
            yield "Monitor heartbeat", "Received"
            if pulse["age"] is not None:
                stamp = datetime.fromtimestamp(pulse["at"] - pulse["age"], tz=now.tzinfo)
                yield "Last backup", timezone.localtime(stamp).strftime("%d %b, %H:%M")
            else:
                yield "Last backup", "Unavailable"
        else:
            yield "Monitor heartbeat", "Missing"
            yield "Last backup", "Unverified"
        if running:
            yield "Media check", "In progress"
        elif media:
            yield "Media check", timezone.localtime(media["at"]).strftime("%d %b, %H:%M")
            if media.get("signature"):
                yield "Scanner definitions", f'{int((now-media["signature"]).total_seconds() / 3600)} hours old'
        else:
            yield "Media check", "Due"
    except Exception:
        yield "Monitor", "Unavailable"
    held = ContentReport.objects.filter(status__in=ContentReport.OPEN_STATUSES, reason__in=ContentReport.PRIORITY_REASONS)
    yield "Priority reports", held.count()
    yield "Scans outside clean state", MediaScan.objects.exclude(state="clean").count()
    totals = [apps.get_model(label).objects.aggregate(total=Count("pk"), files=Count("media_digest")) for label in MODELS]
    yield "Private files", sum(t["files"] for t in totals)
    yield "Database media", sum(t["total"] - t["files"] for t in totals)


@require_http_methods(["GET", "POST"])
def console(request, site):
    if not request.user.is_superuser:
        raise PermissionDenied
    if request.method == "POST":
        return actions(request)
    now = timezone.now()
    report = assess(quick=True)
    groups = []
    for key, (label, passed, *link) in GROUPS.items():
        issues = report["checks"][key]
        advice = [ADVICE.get(code, "Check unavailable. Inspect the restricted operator log and retry.") for code in issues]
        groups.append(dict(key=key, title=label, issues=advice, passed=passed,
                           url=reverse("admin:" + link[1], args=link[2:]) if link else "",
                           link=link[0] if link else ""))
    tab = request.GET.get("tab", "checks")
    reviews = list(readiness.reviews()) if tab == "reviews" else []
    history = []
    if tab == "history":
        for item in LaunchReview.objects.select_related("reviewer").order_by("-pk")[:50]:
            history.append((readiness.REVIEWS.get(item.topic, ("Previous review",))[0], item))
    return render(request, "admin/readiness.html", {
        **site.each_context(request), "title": "Production readiness", "now": now,
        "environment": settings.APP_ENV.capitalize(), "blocked": report["status"] == "blocked",
        "groups": sorted(groups, key=lambda g: not g["issues"]), "signals": list(signals(now)),
        "attention": sum(bool(g["issues"]) for g in groups), "pending": len(report["checks"]["reviews"]),
        "tab": tab, "reviews": reviews, "history": history,
    })
