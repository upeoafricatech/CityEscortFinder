from datetime import timedelta

import pytest
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from apps.accounts import readiness, tasks
from apps.accounts.management.commands import check_release
from apps.accounts.models import ConsoleAccess, LaunchReview, PlatformSettings, User
from apps.activity.models import ActivityEvent
from apps.locations.admin_forms import CountryForm
from apps.locations.models import Country
from apps.profiles.models import ContentReport, MediaScan
from apps.subscriptions.models import BillingConfiguration
from config.staff_access import STAFF_SESSION

pytestmark = pytest.mark.django_db
PATH = "/admin/readiness/"


@pytest.fixture
def console(client, settings):
    settings.ROOT_URLCONF = "config.owner_urls"
    settings.ADMIN_EMAIL_DOMAINS = {"example.test"}
    user = User.objects.create_superuser("operator@example.test", None)
    client.force_login(user)
    session = client.session
    session[STAFF_SESSION] = str(user.pk)
    session.save()
    client.cookies[settings.OWNER_SESSION_COOKIE_NAME] = session.session_key
    del client.cookies[settings.SESSION_COOKIE_NAME]
    return client, user


def decision(item, action="confirm"):
    return {"action": action, "ack": "yes", "topic": item["topic"], "revision": item["revision"], "digest": item["digest"]}


def test_no_leaks_or_implicit_approval(console, monkeypatch):
    client, user = console
    case = ContentReport.objects.create(scope="request", reason="withdraw", details="Sensitive details")
    assert Client().get(PATH).status_code == 302
    strict = Client(enforce_csrf_checks=True)
    strict.cookies = client.cookies
    assert strict.post(PATH, {"action": "media"}).status_code == 403
    monkeypatch.setattr(check_release, "media", lambda _: pytest.fail("HTTP cannot scan private files"))
    response = client.get(PATH)
    assert response.status_code == 200 and "no-store" in response["Cache-Control"]
    for text in ("Production readiness", "Launch blocked", "Triage urgent", "Unverified", "Add the sender name"):
        assert text in response.content.decode()
    assert case.details.encode() not in response.content
    assert not PlatformSettings.objects.exists() and not LaunchReview.objects.exists()
    assert not Country.objects.filter(enabled=True).exists()
    user.is_superuser = False
    user.save()
    ConsoleAccess.objects.create(user=user, role="finance")
    for response in (client.get(PATH), client.post(PATH, {"action": "media"})):
        assert response.status_code == 403


def test_save_identity_uses_actual_settings(console):
    client, _ = console
    assert set(readiness.identity_issues()) == {"operator-name", "support-email", "privacy-email", "sender-name"}
    assert client.post("/admin/settings/", {"operator_name": "Directory Ltd", "privacy_email": "privacy@directory.co.ke"}).status_code == 302
    assert client.post("/admin/settings/messaging/", {"support_email": "team@example.test", "sender_name": "Directory"}).status_code == 302
    assert readiness.identity_issues() == ["support-email"]
    assert client.post("/admin/settings/messaging/", {"support_email": "team@directory.co.ke", "sender_name": "Directory"}).status_code == 302
    assert readiness.identity_issues() == []
    assert b"Operator, support" in client.get(PATH).content


def test_review_is_explicit_versioned_and_reversible(console):
    client, user = console
    pending = client.get(PATH + "?tab=reviews").context["reviews"]
    payload = decision(pending[0])
    assert client.post(PATH, {**payload, "ack": ""}).status_code == 400
    assert not LaunchReview.objects.exists()
    for item in pending:
        assert client.post(PATH, decision(item)).status_code == 302
    assert not readiness.review_issues()
    assert b"Launch blocked" in client.get(PATH).content
    client.post(PATH, payload)
    assert LaunchReview.objects.count() == len(pending)
    assert ActivityEvent.objects.filter(resource="accounts.launchreview").count() == len(pending)
    client.post(PATH, decision(next(readiness.reviews()), "reopen"))
    assert readiness.review_issues() == ["legal"]
    assert LaunchReview.objects.filter(reviewer=user, confirmed=False, revision=2).exists()
    assert b"Reopened" in client.get(PATH + "?tab=history").content
    BillingConfiguration.objects.create(pk=1, offline_enabled=True, offline_instructions="Private destination")
    assert set(readiness.review_issues()) == {"legal", "collections", "rehearsal"}
    assert b"Private destination" not in client.get(PATH + "?tab=reviews").content
    old = decision(next(readiness.reviews()))
    PlatformSettings.objects.create(pk=1, operator_name="New company")
    client.post(PATH, old)
    assert set(readiness.review_issues()) == set(readiness.REVIEWS)


def test_heartbeat_missing_stale_and_reporting(console):
    client, _ = console
    assert readiness.operations_issues() == ["monitor-missing"]
    pulse = {"at": timezone.now().timestamp(), "age": 60, "issues": ["backup-attention"]}
    cache.set(readiness.HEARTBEAT, pulse)
    assert b"Check the latest backup" in client.get(PATH).content
    cache.set(readiness.HEARTBEAT, {**pulse, "issues": []})
    assert readiness.operations_issues() == []
    cache.set(readiness.HEARTBEAT, {**pulse, "age": 7 * 3600, "issues": []})
    assert readiness.operations_issues() == ["backup-attention"]
    cache.set(readiness.HEARTBEAT, {**pulse, "at": pulse["at"] - 181})
    assert readiness.operations_issues() == ["monitor-missing"]


def test_background_checks_expire_and_fail_closed(console, monkeypatch):
    client, _ = console
    assert check_release.recent_media("storage") == ["media-unchecked"]
    calls = []
    monkeypatch.setattr(tasks.verify_media, "apply_async", lambda **kw: calls.append(kw["args"][0]))
    client.post(PATH, {"action": "media"})
    client.post(PATH, {"action": "media"})
    assert len(calls) == 1 and check_release.recent_media("storage") == ["media-running"]
    monkeypatch.setattr(tasks, "media", lambda _: [])
    monkeypatch.setattr(tasks, "version", lambda: ("engine", timezone.now()))
    tasks.verify_media(calls[0])
    assert not check_release.recent_media("storage") and not check_release.recent_media("scanning")
    import uuid
    MediaScan.objects.create(model_name="profilephoto", object_id=uuid.uuid4(), state="blocked")
    assert check_release.recent_media("scanning") == ["scanner-or-quarantine"]
    cache.set(readiness.MEDIA, {"at": timezone.now() - timedelta(hours=2)})
    assert check_release.recent_media("storage") == ["media-unchecked"]


def test_only_new_production_openings_require_checks(settings):
    country = Country.objects.create(code="KE", currency="KES", name="Kenya")
    data = {"code": "KE", "name": "Kenya", "currency": "KES", "enabled": True}
    settings.PRODUCTION = True
    assert "enabled" in CountryForm(data, instance=country).errors
    country.refresh_from_db()
    assert not country.enabled
    country.enabled = True
    assert CountryForm({**data, "enabled": False}, instance=country).is_valid()
    settings.PRODUCTION = False
    assert CountryForm(data, instance=country).is_valid()
