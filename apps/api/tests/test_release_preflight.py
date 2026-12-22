import io
import json
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.accounts.management.commands import check_release
from apps.accounts.models import ConsoleAccess, User
from apps.accounts.release import (
    data_issues,
    safety_issues,
    staff_issues,
    visibility_digest,
)
from apps.locations.models import AgencyPhoto, City, Country, MassageAgency, Region
from apps.profiles.models import ContentReport, Profile

pytestmark = pytest.mark.django_db


def test_release_blocks_local_data_and_redacts_failure(monkeypatch, settings):
    settings.APP_ENV = "test"
    settings.MEDIA_SCANNER_HOST = ""
    member = User.objects.create_user("private@example.test")
    Profile.objects.create(owner=member, local_sample="sample")
    case = ContentReport.objects.create(scope="request", reason="withdraw", details="private report body")
    assert "test-data-present" in data_issues()
    assert "priority-reports-open" in safety_issues()

    def unavailable(*args):
        raise RuntimeError("private provider error")

    monkeypatch.setattr(check_release, "payment_health", unavailable)
    out = io.StringIO()
    with pytest.raises(CommandError):
        call_command("check_release", stdout=out)
    report = json.loads(out.getvalue())
    assert report["status"] == "blocked"
    assert report["checks"]["finance"] == ["finance-check-unavailable"]
    assert "priority-reports-open" in report["checks"]["safeguarding"]
    assert "administrator-recovery" in report["checks"]["staff"]
    for hidden in [member.email, str(member.pk), case.details, "private provider error"]:
        assert hidden not in out.getvalue()
    case.refresh_from_db()
    assert not case.held and case.status == "new"


def test_release_distinguishes_manual_from_express_and_never_authorizes_launch(monkeypatch):
    for name in ("identity_issues", "operations_issues", "review_issues"):
        monkeypatch.setattr(check_release.readiness, name, lambda: [])
    for name in ("configuration", "migrations", "data_issues", "staff_issues", "safety_issues", "media"):
        monkeypatch.setattr(check_release, name, lambda *args: [])
    status = {"manual": True, "checkout": False, "activation": 0, "review": 0, "problems": [], "mode": "sandbox"}
    monkeypatch.setattr(check_release, "payment_health", lambda: status)
    assert check_release.assess()["status"] == "manual-review-required"
    assert check_release.assess(True)["checks"]["finance"] == ["live-express-unavailable"]
    status.update(mode="live", checkout=True, review=1)
    assert check_release.assess(True)["checks"]["finance"] == ["payment-reconciliation"]
    status.update(review=0)
    assert "release-authorization" in check_release.assess(True)["manual_review"]


def test_staff_readiness_requires_separate_enrolled_admins(settings):
    settings.ADMIN_EMAIL_DOMAINS = {"example.test"}
    for index in range(2):
        user = User.objects.create_superuser(f"operator{index}@example.test", None)
        assert "administrator-recovery" in staff_issues()
        ConsoleAccess.objects.create(user=user, role="admin", enrolled_at=timezone.now(), authenticator="test-only")
    assert not staff_issues()
    user.is_active = False
    user.save()
    assert "administrator-recovery" in staff_issues()


def test_visibility_comparison_detects_withdrawal_holds_and_deleted_subjects():
    member = User.objects.create_user("private@example.test")
    profile = Profile.objects.create(owner=member, publication_consent=True)
    country = Country.objects.create(code="XZ", name="Test", currency="KES")
    city = City.objects.create(region=Region.objects.create(country=country, name="Test"), name="Test")
    agency = MassageAgency.objects.create(owner=member, city=city, name="Example", publication_consent=True)
    photo = AgencyPhoto.objects.create(agency=agency, status="approved", data=b"test")
    report = ContentReport.objects.create(agency=agency, scope="media", reason="withdraw", media_id=photo.pk)
    original = visibility_digest()
    User.objects.filter(pk=member.pk).update(last_login=timezone.now())
    assert visibility_digest() == original
    for row, field, value in (
        (profile, "publication_consent", False), (report, "held", True),
        (agency, "publication_consent", False), (photo, "status", "rejected"),
    ):
        previous = getattr(row, field)
        type(row).objects.filter(pk=row.pk).update(**{field: value})
        assert visibility_digest() != original
        type(row).objects.filter(pk=row.pk).update(**{field: previous})
        assert visibility_digest() == original
    profile.delete()
    assert visibility_digest() != original


def test_expired_assurance_and_closed_cases_are_independent(settings):
    settings.VERIFICATION_VALID_DAYS = 30
    owner = User.objects.create_user("owner@example.test")
    now = timezone.now()
    profile = Profile.objects.create(
        owner=owner, publication_consent=True, paused=False, moderation_status="approved",
        age_verified_at=now - timedelta(days=31), identity_verified_at=now,
    )
    ContentReport.objects.create(profile=profile, reason="removal", held=True, status="resolved")
    assert safety_issues() == ["profile-assurance-review"]
    Profile.objects.filter(pk=profile.pk).update(age_verified_at=now)
    assert not safety_issues()
