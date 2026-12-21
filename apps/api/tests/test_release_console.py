import base64
import re
import time
from datetime import timedelta
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.hashes import SHA1
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from django.core import mail
from django.test import Client
from django.utils import timezone

from apps.accounts.models import ConsoleAccess, User
from apps.activity.models import ActivityEvent
from apps.locations.agencies import current_checks
from apps.locations.models import (
    AgencyRosterEntry,
    City,
    Country,
    MassageAgency,
    Region,
)
from apps.profiles.models import Profile
from config.staff_access import issue_owner_invitation

pytestmark = pytest.mark.django_db
PASSWORD = "Test-only-Violet-2527-Quarry"


@pytest.fixture(autouse=True)
def console(settings):
    settings.ROOT_URLCONF = "config.owner_urls"
    settings.ADMIN_EMAIL_DOMAINS = {"staff.test"}
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


def operator(settings, role):
    email = f"{role}@staff.test"
    settings.ADMIN_INVITE_EMAILS = {email}
    invitation = issue_owner_invitation(email, role)
    client = Client()
    response = client.post("/admin/signup/", {
        "email": email, "invitation": invitation, "password": PASSWORD, "confirmation": PASSWORD,
    })
    assert response.status_code == 302
    user = User.objects.get(email=email)
    assert user.is_superuser == (role == "admin")
    assert client.post("/admin/login/", {"username": email, "password": PASSWORD}).status_code == 302
    return client, user


@pytest.mark.parametrize("role,landing", [
    ("moderator", "reviews"), ("verifier", "reviews"), ("finance", "finance"),
    ("audit", "activity"), ("support", "assistance"), ("content", "announcements/announcement"),
])
def test_role_boundaries(settings, role, landing):
    client, user = operator(settings, role)
    assert client.get("/admin/").url == "/admin/" + landing + "/"
    assert client.get("/admin/" + landing + "/").status_code == 200
    for private in ["settings/", "invite/", "staff/", "billing/", "accounts/user/", "alerts/"]:
        assert client.get("/admin/" + private).status_code == 403
    assert client.post("/admin/finance/", {"action": "save"}).status_code == 403
    if role != "verifier" and role != "moderator":
        assert client.get("/admin/reviews/").status_code == 403
    if role == "moderator":
        assert client.get("/admin/reviews/?queue=checks").status_code == 403
        assert client.get("/admin/profiles/contentreport/").status_code == 200
    if role == "verifier":
        assert client.get("/admin/reviews/?queue=photos").status_code == 403
    if role == "support":
        assert client.post("/admin/assistance/", {"email": user.email}).context["member"] is None
    if role == "audit":
        assert client.post("/admin/activity/").status_code == 403
    if role == "finance":
        assert client.get("/admin/subscriptions/membershipreceipt/").status_code == 200
    user.sessions_revoked_at = timezone.now()
    user.save()
    assert not client.get("/admin/session/").json()["signed_in"]


def test_factor_enrollment_replay_and_reset(settings):
    settings.CONSOLE_MFA = True
    settings.CONSOLE_MFA_KEY = Fernet.generate_key()
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    client, user = operator(settings, "admin")
    challenge = "/admin/factor/"
    assert not client.get("/admin/session/").json()["signed_in"]
    assert client.get(challenge).context["email_step"]
    assert client.post(challenge, {"code": "wrong"}).context["error"]
    mail_code = re.search(r"\d{8}", mail.outbox[0].body).group()
    assert client.post(challenge, {"code": mail_code}).status_code == 302
    secret = client.get(challenge).context["secret"]
    totp = TOTP(base64.b32decode(secret), 6, SHA1(), 30)
    current = totp.generate(int(time.time())).decode()
    assert client.post(challenge, {"code": current}).url == "/admin/"
    assert client.get("/admin/session/").json()["signed_in"]
    assert secret not in ConsoleAccess.objects.get(user=user).authenticator
    client.post("/admin/logout/")
    client.post("/admin/login/", {"username": user.email, "password": PASSWORD})
    assert client.post(challenge, {"code": current}).context["error"]
    assert not client.get("/admin/session/").json()["signed_in"]
    assert not mail.outbox[1:]
    assert ActivityEvent.objects.filter(operation="Factor rejected").exists()


def test_host_boundary(settings):
    settings.PRODUCTION = settings.CONSOLE_ENABLED = True
    settings.CONSOLE_HOST = "console.example.test"
    settings.ALLOWED_HOSTS = ["console.example.test", "public.example.test"]
    client = Client()
    assert client.get("/admin/login/", HTTP_HOST="public.example.test").status_code == 404
    assert client.get("/admin/login/", HTTP_HOST=settings.CONSOLE_HOST).status_code == 200
    assert client.get("/api/v1/", HTTP_HOST=settings.CONSOLE_HOST).status_code == 404


def test_separate_check_decisions_and_expiry(settings):
    verifier, user = operator(settings, "verifier")
    member = User.objects.create_user("test-member@example.test")
    profile = Profile.objects.create(owner=member, display_name="Test member", publication_consent=True)
    url = "/admin/reviews/?queue=checks"
    assert verifier.get(url).status_code == 200
    case = str(uuid4())
    data = {"case": case, "item": profile.pk, "version": profile.updated_at.isoformat(), "decision": "age"}
    assert verifier.post(url, data).status_code == 302
    assert verifier.post(url, data).status_code == 409
    profile.refresh_from_db()
    assert profile.age_verified_at and not profile.identity_verified_at
    for action in ["identity", "revoke-age", "withdraw"]:
        data.update(decision=action, version=profile.updated_at.isoformat())
        assert verifier.post(url, data).status_code == 302
        profile.refresh_from_db()
    assert profile.identity_verified_at and not profile.age_verified_at and not profile.publication_consent
    assert ActivityEvent.objects.filter(resource="review.checks", actor_key=user.pk.hex).count() == 4
    profile.identity_verified_at = timezone.now() - timedelta(days=settings.VERIFICATION_VALID_DAYS)
    assert "identity" in profile.publication_blockers()


def test_managed_consent_and_revocation(settings):
    verifier, _ = operator(settings, "verifier")
    country = Country.objects.create(code="KE", name="Kenya", currency="KES")
    city = City.objects.create(name="City", region=Region.objects.create(name="Region", country=country))
    agency = MassageAgency.objects.create(city=city, name="Test agency")
    entry = AgencyRosterEntry.objects.create(agency=agency, status="review", display_name="Fixture",
        permission_at=timezone.now(), contact_source="personal", contact_phone="+254700000000")
    url = "/admin/reviews/?queue=roster"
    data = {"item": entry.pk, "version": entry.revision, "case": uuid4(), "decision": "verify"}
    assert verifier.post(url, data).status_code == 403
    assert verifier.post(url, {**data, "adult": "on", "identity": "on", "consent": "on"}).status_code == 302
    entry.refresh_from_db()
    assert entry.consent_verified and entry.status == "review"
    assert current_checks(entry)
    entry.verification.checked_at = timezone.now() - timedelta(days=settings.VERIFICATION_VALID_DAYS)
    assert not current_checks(entry)
    entry.refresh_from_db()
    entry.revision += 1
    assert not current_checks(entry)
    entry.refresh_from_db()
    assert verifier.post(url, {**data, "version": entry.revision, "decision": "withdraw"}).status_code == 302
    entry.refresh_from_db()
    assert not entry.consent_verified and entry.status == "removed"


def test_staff_role_change_signout_and_authenticator_reset(settings):
    admin, _ = operator(settings, "admin")
    support, staff = operator(settings, "support")
    path = f"/admin/staff/{staff.pk}/"
    assert support.get("/admin/assistance/").status_code == 200
    assert support.post(path + "role/", {"role": "admin"}).status_code == 403
    assert admin.post(path + "role/", {"role": "audit"}).status_code == 302
    assert not support.get("/admin/session/").json()["signed_in"]
    support.post("/admin/login/", {"username": staff.email, "password": PASSWORD})
    assert support.get("/admin/activity/").status_code == 200
    assert support.get("/admin/assistance/").status_code == 403
    ConsoleAccess.objects.filter(user=staff).update(authenticator="test-marker", last_step=99)
    assert admin.post(path + "reset-factor/").status_code == 302
    assert not support.get("/admin/session/").json()["signed_in"]
    assert ConsoleAccess.objects.get(user=staff).authenticator == ""


def test_moderation_and_private_media(settings):
    from apps.profiles.models import ProfilePhoto

    moderator, _ = operator(settings, "moderator")
    member = User.objects.create_user("test-member@example.test")
    profile = Profile.objects.create(owner=member, display_name="Test member", moderation_status="pending")
    photo = ProfilePhoto.objects.create(profile=profile, kind="main", data=b"test", consented_at=timezone.now())
    url = "/admin/reviews/?queue=listings"
    assert moderator.get(url).status_code == 200
    data = {"decision": "approved", "version": profile.updated_at.isoformat(), "item": profile.pk}
    assert moderator.post(url, data).status_code == 302
    profile.refresh_from_db()
    assert profile.moderation_status == "approved" and not profile.age_verified_at and not profile.publication_consent
    assert moderator.post(url, data).status_code == 409
    photo_url = f"/admin/reviews/photos/{photo.pk}/"
    assert moderator.get(photo_url).content == b"test"
    assert "no-store" in moderator.get(photo_url)["Cache-Control"]
    assert Client().get(photo_url).status_code == 302
    assert moderator.post("/admin/reviews/?queue=photos",
                          {"decision": "approved", "item": photo.pk, "version": "pending"}).status_code == 302
    photo.refresh_from_db()
    assert photo.status == "approved" and not ProfilePhoto.published().exists()
    assert moderator.post(url, {**data, "decision": "hold", "version": profile.updated_at.isoformat()}).status_code == 302
    profile.refresh_from_db()
    assert profile.moderation_status == "restricted" and profile.paused


def test_production_session_requires_factor(settings):
    staff, _ = operator(settings, "admin")
    settings.CONSOLE_MFA = True
    assert staff.get("/admin/").url == "/admin/login/"
    assert not staff.get("/admin/session/").json()["signed_in"]
    assert Client(enforce_csrf_checks=True).post("/admin/factor/", {"code": "123456"}).status_code == 403


def test_individual_checks_expire_across_reads(settings):
    from apps.profiles.models import ProfilePhoto
    from apps.subscriptions.models import MembershipPlan, Subscription

    now = timezone.now()
    country = Country.objects.create(code="KE", name="Kenya", currency="KES", enabled=True)
    city = City.objects.create(name="City", region=Region.objects.create(name="Region", country=country))
    member = User.objects.create_user("member@example.test", email_verified_at=now, adult_policy_acknowledged_at=now)
    profile = Profile.objects.create(owner=member, display_name="Fixture", city=city, publication_consent=True,
        moderation_status="approved", paused=False, age_verified_at=now, identity_verified_at=now)
    Subscription.objects.create(owner=member, country=country, status="active", starts_at=now,
        ends_at=now + timedelta(days=30), plan=MembershipPlan.objects.create(name="Fixture", slug="fixture"))
    ProfilePhoto.objects.create(profile=profile, kind="main", data=b"test", consented_at=now, status="approved")
    assert ProfilePhoto.published().exists()
    for stamp in [now - timedelta(days=settings.VERIFICATION_VALID_DAYS), now + timedelta(hours=1)]:
        Profile.objects.filter(pk=profile.pk).update(identity_verified_at=stamp)
        assert not Profile.objects.published().exists()
        assert not ProfilePhoto.published().exists()

def test_agency_replacement_review_desk(settings, tmp_path, django_capture_on_commit_callbacks):
    from apps.locations.models import AgencyRosterMedia, RosterVerification
    from apps.profiles.private_media import create_upload, media_path

    settings.PRIVATE_MEDIA_ROOT = str(tmp_path)
    moderator, _ = operator(settings, "moderator")
    country = Country.objects.create(code="KE", name="Kenya", currency="KES")
    city = City.objects.create(name="City", region=Region.objects.create(name="Region", country=country))
    agency = MassageAgency.objects.create(city=city, name="Test agency")
    entry = AgencyRosterEntry.objects.create(
        agency=agency, status="active", display_name="Test member", permission_at=timezone.now(),
        contact_source="personal", contact_phone="+254700000000",
        age_verified=True, identity_verified=True, consent_verified=True,
    )
    fields = dict(entry=entry, kind="main", consented_at=timezone.now())
    original = create_upload(AgencyRosterMedia, **fields, status="approved", data=b"old")
    replacement = create_upload(AgencyRosterMedia, **fields, replaces=original, data=b"new")
    url = "/admin/reviews/?queue=roster-files"
    decision = {"item": replacement.pk, "version": "pending", "decision": "approved"}
    assert moderator.post(url, decision).status_code == 403
    RosterVerification.objects.create(entry=entry, checked_at=timezone.now(), revision=entry.revision)
    assert b"Replacement" in moderator.get(url).content
    assert moderator.get(f"/admin/reviews/roster-files/{replacement.pk}/").content == b"new"
    with django_capture_on_commit_callbacks(execute=True):
        assert moderator.post(url, decision).status_code == 302
        assert media_path(original).exists()
    assert not media_path(original).exists()
    assert entry.media.get(status="approved", replaces=None).pk == replacement.pk
    assert moderator.post(url, decision).status_code == 409

def test_finance_environment_and_statement_closure(settings):
    from django.core.management import call_command
    from django.core.management.base import CommandError

    from apps.subscriptions.models import BillingConfiguration, DarajaSandboxPayment
    from apps.subscriptions.readiness import payment_health

    finance, staff = operator(settings, "finance")
    member = User.objects.create_user("test-member@example.test")
    url = "/admin/finance/?tab=stk"
    params = dict(owner=member, amount=500, term_days=7, status="review", plan_name="Regular")
    live = DarajaSandboxPayment.objects.create(**params, is_sandbox=False, checkout_id="live-only")
    test = DarajaSandboxPayment.objects.create(**params, checkout_id="test-only")
    administrator, _ = operator(settings, "admin")
    settings.APP_ENV = "production"
    settings.DARAJA_LIVE_ENABLED = False
    billing = administrator.get("/admin/billing/?method=daraja")
    assert b"live_stk_enabled" in billing.content and b"Sandbox only" not in billing.content
    assert administrator.get("/admin/").context["metrics"]["sandbox"] is False
    page = finance.get(url)
    assert b"live-only" in page.content and b"test-only" not in page.content
    assert payment_health()["review"] == 1
    assert payment_health()["problems"]
    data = {"action": "no-debit", "matched": "on", "attempt": test.pk}
    assert finance.post(url, data).status_code == 404
    data["attempt"] = live.pk
    live.next_check_at = timezone.now() + timedelta(seconds=30)
    live.save()
    assert finance.post(url, data).status_code == 302
    live.refresh_from_db()
    assert live.status == "review"
    live.next_check_at = None
    live.save()
    assert finance.post(url, data).status_code == 302
    live.refresh_from_db()
    assert live.status == "failed" and live.closed_by_id == staff.pk and live.closed_at
    assert finance.post(url, data).status_code == 404
    with pytest.raises(CommandError):
        call_command("check_payments")
    BillingConfiguration.objects.update_or_create(pk=1, defaults={"mpesa_enabled": True, "mpesa_till": "123456"})
    call_command("check_payments")
    with pytest.raises(CommandError):
        call_command("check_payments", require_stk=True)
    live.status = "confirmed"
    live.save()
    assert any("Receipt mismatches" in issue for issue in payment_health()["problems"])

def test_scan_retry_and_staff_approval_are_independent(settings, monkeypatch):
    from apps.profiles import scanning
    from apps.profiles.models import ProfilePhoto

    moderator, _ = operator(settings, "moderator")
    settings.MEDIA_SCAN_REQUIRED = True
    profile = Profile.objects.create(owner=User.objects.create_user("case@example.test"), display_name="Fixture")
    photo = ProfilePhoto.objects.create(profile=profile, kind="portfolio", data=b"test", consented_at=timezone.now())
    queue = "/admin/reviews/?queue=photos"
    file = f"/admin/reviews/photos/{photo.pk}/"
    data = {"decision": "approved", "version": "pending", "item": photo.pk}
    assert b"Retry scan" in moderator.get(queue).content
    assert moderator.get(file).status_code == 404
    assert moderator.post(queue, data).status_code == 404
    monkeypatch.setattr(scanning, "inspect_bytes", lambda _: ("clean", "fixture", timezone.now()))
    assert moderator.post(queue, {**data, "decision": "retry"}).status_code == 302
    photo.refresh_from_db()
    assert photo.status == "pending"
    assert moderator.get(file).content == b"test"
    assert moderator.post(queue, data).status_code == 302
    photo.refresh_from_db()
    assert photo.status == "approved"
