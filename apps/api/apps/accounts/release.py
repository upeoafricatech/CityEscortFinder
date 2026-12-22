"""Read-only checks shared by the release rehearsal and the operations probe."""
import hashlib
import json
from datetime import timedelta

from django.apps import apps
from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import connection, transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.locations.models import AgencyPhoto, AgencyRosterEntry, Country
from apps.profiles.models import ContentReport, Profile
from apps.subscriptions.models import (
    DarajaSandboxPayment,
    MembershipReceipt,
    Subscription,
)
from config.staff_access import eligible_owner

from .models import User


def safety_issues():
    issues = []
    if ContentReport.objects.filter(
        status__in=ContentReport.OPEN_STATUSES, reason__in=ContentReport.PRIORITY_REASONS,
    ).exists():
        issues.append("priority-reports-open")
    now = timezone.now()
    earliest = now - timedelta(days=settings.VERIFICATION_VALID_DAYS)
    if Profile.objects.filter(
        trashed_at=None, moderation_status="approved", publication_consent=True, paused=False,
    ).exclude(
        age_verified_at__gt=earliest, age_verified_at__lte=now,
        identity_verified_at__gt=earliest, identity_verified_at__lte=now,
    ).exists():
        issues.append("profile-assurance-review")
    if AgencyRosterEntry.objects.filter(status="active", profile__isnull=True).exclude(
        permission_at__isnull=False, age_verified=True, identity_verified=True, consent_verified=True,
        verification__revision=F("revision"), verification__checked_at__gt=earliest,
        verification__checked_at__lte=now,
    ).exists():
        issues.append("roster-assurance-review")
    return issues


def data_issues():
    issues = []
    if (Profile.objects.filter(local_sample__isnull=False).exists()
            or AgencyRosterEntry.objects.filter(preview_position__isnull=False).exists()
            or AgencyPhoto.objects.filter(illustrated=True).exists()
            or User.objects.filter(email__iendswith=".test").exists()):
        issues.append("test-data-present")
    if (DarajaSandboxPayment.objects.filter(is_sandbox=True).exists()
            or MembershipReceipt.objects.filter(reference__startswith="DARAJA-SBX-").exists()):
        issues.append("sandbox-records-present")
    if Subscription.objects.filter(status="active", ends_at__gt=timezone.now()).filter(
        Q(plan=None) | Q(owner=None)
    ).exists():
        issues.append("unlinked-active-terms")
    if Country.objects.filter(enabled=True).exists():
        issues.append("market-already-open")
    return issues


def staff_issues():
    admins = 0
    issues = []
    for user in User.objects.filter(is_staff=True, is_active=True).select_related("console"):
        access = getattr(user, "console", None)
        if not eligible_owner(user) or not access or not access.enrolled_at or not access.authenticator:
            issues.append("staff-access-review")
        elif user.is_superuser:
            admins += 1
    if admins < 2:
        issues.append("administrator-recovery")
    return sorted(set(issues))


# Snapshot the fields that affect publication. Never serialize credentials, files,
# session activity or report text into a host-side log or an operator report.
VISIBILITY = {
    "accounts.User": ("is_active", "trashed_at", "email_verified_at", "adult_policy_acknowledged_at"),
    "accounts.ListingOnboarding": ("owner_id", "agency_consent", "agency_contact_phone"),
    "locations.Country": ("enabled", "listed_in_directory"),
    "locations.City": ("region_id", "listed_in_directory"),
    "locations.Region": ("country_id",),
    "profiles.Profile": (
        "owner_id", "trashed_at", "paused", "moderation_status", "publication_consent",
        "age_verified_at", "identity_verified_at", "show_age", "share_contact", "share_viber",
        "share_demographics", "share_appearance", "updated_at", "contact_phone", "city_id", "area_id",
        "publication_payment_override", "publication_override_ends_at", "local_sample",
    ),
    "locations.MassageAgency": ("owner_id", "approved", "publication_consent", "show_calls", "show_whatsapp", "city_id"),
    "locations.AgencyRosterEntry": (
        "agency_id", "profile_id", "status", "permission_at", "consent_verified",
        "age_verified", "identity_verified", "revision", "contact_phone", "contact_source", "preview_position",
    ),
    "locations.AgencyCapacityRequest": ("agency_id", "term_id", "status", "requested_limit"),
    "locations.RosterVerification": ("entry_id", "revision", "checked_at"),
    "profiles.ContentReport": ("scope", "profile_id", "agency_id", "person_id", "media_id", "held", "status"),
    "profiles.MediaScan": ("model_name", "object_id", "state", "digest"),
    "subscriptions.Subscription": ("owner_id", "country_id", "plan_id", "status", "starts_at", "ends_at"),
    "profiles.ProfilePhoto": ("profile_id", "status", "media_digest", "kind", "consented_at"),
    "profiles.ProfileVideo": ("profile_id", "status", "media_digest", "consented_at"),
    "locations.AgencyPhoto": ("agency_id", "status", "media_digest", "cover"),
    "locations.AgencyRosterMedia": ("entry_id", "status", "media_digest", "kind", "consented_at"),
}


def visibility_digest():
    """Compare snapshots on the same code version, with writes paused at cutover."""
    digest = hashlib.sha256()
    outermost = not connection.in_atomic_block
    with transaction.atomic():
        if connection.vendor == "postgresql" and outermost:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        for label, fields in VISIBILITY.items():
            digest.update(label.encode())
            rows = apps.get_model(label).objects.order_by("pk").values_list("pk", *fields)
            for row in rows.iterator(chunk_size=1000):
                digest.update(json.dumps(row, cls=DjangoJSONEncoder, separators=(",", ":")).encode())
                digest.update(b"\n")
    return digest.hexdigest()
