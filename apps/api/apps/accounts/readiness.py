"""Read-only checks and scoped review records shared by the console and release command."""
import json
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from django.utils.crypto import salted_hmac

from apps.subscriptions.models import BillingConfiguration

from .models import LaunchReview, PlatformSettings

REVIEWS = {
    "legal": ("Business & public access",
              "Confirm counsel has reviewed permitted markets, advertising, agency activity, visitor age controls and the published terms."),
    "privacy": ("Privacy & data protection",
                "Verify registration and impact assessment obligations, consent, hosting locations, processors and privacy requests."),
    "safety": ("Safeguarding & urgent removals",
               "Confirm named cover and escalation deadlines. Rehearse independent adult, identity and consent checks, an agency withdrawal and a media takedown."),
    "retention": ("Retention & recovery",
                  "Approve disposal periods for verification, case, financial and backup records. Rehearse restoring holds and withdrawals."),
    "collections": ("Payment authorization",
                    "Verify written provider approval for this activity, receiving destinations, settlement, refunds and the eTIMS matching procedure."),
    "rehearsal": ("Private rehearsal",
                  "Check the exact candidate’s CI, device and provider tests, MFA recovery, backup restore, alert delivery, security review and load results."),
}

HEARTBEAT = "readiness:monitor:v1"
MEDIA = "readiness:media:v1"
PENDING = "readiness:running:v1"


def identity_issues():
    record = PlatformSettings.objects.filter(pk=1).only("operator_name", "privacy_email", "support_email", "sender_name").first()
    issues = []
    for field in ("operator_name", "privacy_email", "support_email", "sender_name"):
        value = getattr(record, field, "").strip()
        if field.endswith("_email") and value:
            try:
                validate_email(value)
            except ValidationError:
                value = ""
            domain = value.rpartition("@")[2].lower()
            if domain.endswith((".test", ".invalid", ".example", ".local")) or domain in {
                "localhost", "example.com", "example.org", "example.net"
            }:
                value = ""
        if not value:
            issues.append(field.replace("_", "-"))
    return issues


def review_context():
    # A change of environment, operator or public policy settings needs fresh evidence.
    brand = PlatformSettings.objects.filter(pk=1).values(
        "operator_name", "privacy_email", "support_email", "sender_name", "brand_name",
        "tracking_enabled", "container", "individual_photos", "individual_videos", "agency_photos", "agency_videos",
    ).first()
    billing = BillingConfiguration.objects.filter(pk=1).values(
        "mpesa_enabled", "mpesa_till", "paybill_enabled", "paybill_number", "paybill_account",
        "absa_enabled", "absa_account", "absa_beneficiary", "offline_enabled", "offline_instructions", "live_stk_enabled",
    ).first()
    result = {}
    for topic, wording in REVIEWS.items():
        values = [settings.APP_ENV, settings.APP_BASE_URL, settings.VERIFICATION_VALID_DAYS, brand, topic, wording]
        if topic in {"collections", "rehearsal"}:
            values.append(billing)
        result[topic] = salted_hmac("launch-review", json.dumps(values, sort_keys=True), algorithm="sha256").hexdigest()
    return result


def reviews():
    digests = review_context()
    latest = LaunchReview.objects.values("topic").annotate(pk_latest=Max("pk")).values("pk_latest")
    saved = {r.topic: r for r in LaunchReview.objects.filter(pk__in=latest).select_related("reviewer")}
    for topic, (title, description) in REVIEWS.items():
        item = saved.get(topic)
        confirmed = bool(item and item.confirmed and item.reviewer_id and item.reviewer.is_active
                         and item.reviewer.is_superuser and item.reviewer.is_staff and item.context_digest == digests[topic])
        yield dict(topic=topic, title=title, description=description, confirmed=confirmed,
                   changed=bool(item and item.confirmed and not confirmed), entry=item,
                   revision=item.revision if item else 0, digest=digests[topic])


def review_issues():
    return [item["topic"] for item in reviews() if not item["confirmed"]]


@transaction.atomic
def record_review(user, topic, revision, digest, confirmed):
    if not user.is_active or not user.is_superuser or topic not in REVIEWS:
        raise ValidationError("Invalid review.")
    current = next(item for item in reviews() if item["topic"] == topic)
    if (str(current["revision"]) != revision or digest != current["digest"]
            or confirmed == current["confirmed"]):
        raise ValidationError("The review has changed. Reload this page.")
    # A unique revision also protects against concurrent first reviews.
    LaunchReview.objects.create(topic=topic, reviewer=user, revision=current["revision"] + 1,
                                confirmed=confirmed, context_digest=digest)


def operations_issues():
    heartbeat = cache.get(HEARTBEAT)
    elapsed = timezone.now().timestamp() - heartbeat["at"] if heartbeat else -1
    if not 0 <= elapsed < 180:
        return ["monitor-missing"]
    issues = set(heartbeat["issues"])
    if heartbeat["age"] is None or not 0 <= heartbeat["age"] + elapsed < 7 * 3600:
        issues.add("backup-attention")
    return sorted(issues)


def media_snapshot():
    result = cache.get(MEDIA)
    if result and timedelta(0) <= timezone.now() - result["at"] < timedelta(hours=1):
        return result
    return None
