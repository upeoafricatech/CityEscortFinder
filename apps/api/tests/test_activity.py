from uuid import uuid4

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.test import Client
from django.urls import include, path, reverse

from apps.accounts.models import ListingOnboarding
from apps.activity.models import ActivityEvent
from apps.locations.models import Country
from apps.profiles.models import ListingService, Profile
from config.staff_access import STAFF_SESSION
from config.urls import urlpatterns


@pytest.mark.django_db
def test_all_business_tables_have_change_triggers():
    # A new model or a SQLite table-rebuilding migration must preserve its audit coverage.
    expected = {
        f"audit_{model._meta.db_table}_{action}"
        for model in apps.get_models(include_auto_created=True)
        if model._meta.app_label in {"accounts", "announcements", "locations", "profiles", "subscriptions"}
        or model._meta.db_table in {"auth_group", "auth_group_permissions"}
        for action in ("create", "update", "delete")
    }
    with connection.cursor() as cursor:
        if connection.vendor == "postgresql":
            cursor.execute("SELECT tgname FROM pg_trigger WHERE NOT tgisinternal")
        else:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='trigger'")
        assert expected <= {row[0] for row in cursor.fetchall()}


@pytest.mark.django_db
def test_preferred_name_change_audits_field_only():
    user = get_user_model().objects.create_user("onboarding-audit@example.test")
    draft, _ = ListingOnboarding.objects.get_or_create(owner=user)
    ListingOnboarding.objects.filter(pk=draft.pk).update(preferred_name="Private example")
    event = ActivityEvent.objects.get(resource="accounts.listingonboarding", action="update")
    assert event.fields == "preferred_name"
    assert "Private example" not in str(vars(event))


@pytest.mark.django_db
def test_committed_changes_bulk_jobs_and_rollback():
    country = Country.objects.create(code="QX", name="Audit fixture")
    events = ActivityEvent.objects.filter(resource="locations.country", record_key="QX")
    assert events.get().source == "system"
    Country.objects.filter(pk=country.pk).update(name="Updated fixture")
    assert events.get(action="update").fields == "name"
    with pytest.raises(ValueError), transaction.atomic():
        country.delete()
        raise ValueError("Cancel edit")
    assert not events.filter(action="delete").exists()
    Country.objects.filter(pk="QX").delete()
    assert events.filter(action="delete").count() == 1


@pytest.mark.django_db
def test_activity_console_search_boundaries_correlation_and_pagination(settings):
    settings.ROOT_URLCONF = tuple([*urlpatterns, path("", include("config.owner_urls"))])
    users = get_user_model().objects
    member = users.create_user("member-audit@example.test")
    staff = users.create_superuser("staff-audit@example.test", None, console_access_granted=True)
    client = Client()
    log = reverse("admin:activity-log")
    assert client.get(log).status_code == 302
    client.force_login(member)
    assert client.get(log).status_code == 302
    private = "secret-receipts@example.test"
    response = client.put("/api/v1/billing/me/preferences/", {"receipt_email": private}, content_type="application/json")
    assert response.status_code == 200
    request_key = response["X-Request-ID"]
    group = ActivityEvent.objects.filter(request_key=request_key)
    change = group.get(resource="subscriptions.billingpreferences")
    assert change.actor_key == member.pk.hex and change.subject_key == member.pk.hex
    assert change.source == "member" and change.action == "create"
    summary = group.get(action="request")
    assert summary.http_status == 200 and summary.duration_ms >= 0
    assert private not in str(list(group.values()))
    assert member.email not in str(list(group.values()))
    denied = client.patch("/api/v1/billing/me/mpesa-till/", {}, content_type="application/json")
    assert ActivityEvent.objects.get(request_key=denied["X-Request-ID"], action="failed").http_status == 400
    client.force_login(staff)
    session = client.session
    session[STAFF_SESSION] = str(staff.pk)
    session.save()
    client.cookies[settings.OWNER_SESSION_COOKIE_NAME] = session.session_key
    del client.cookies[settings.SESSION_COOKIE_NAME]
    search = client.get(log, {"q": member.email, "action": "create", "source": "member"})
    assert search.status_code == 200 and [row.pk for row in search.context["events"]] == [change.pk]
    assert "private, no-store" in search.headers["Cache-Control"] or "no-store" in search.headers["Cache-Control"]
    by_id = client.get(log, {"q": request_key, "action": "all"})
    assert {row.pk for row in by_id.context["events"]} == {summary.pk, change.pk}
    assert not client.get(log, {"q": str(uuid4())}).context["events"]
    assert client.get(log, {"start": "2026-03-01", "end": "2026-02-01"}).context["form"].errors
    assert client.post(log).status_code == 405
    # An owner investigation should page consistently even as other accounts keep working.
    for i in range(52):
        ActivityEvent.objects.create(resource="test.page", record_key=str(i), action="update", source="system")
    first = client.get(log, {"q": "test.page"})
    second = client.get(log + first.context["older"])
    assert len(first.context["events"]) == 50 and len(second.context["events"]) == 2
    assert {r.pk for r in first.context["events"]}.isdisjoint(r.pk for r in second.context["events"])
    assert client.get(log + second.context["newer"]).context["events"] == first.context["events"]


@pytest.mark.django_db
def test_profile_service_event_keeps_both_identifiers():
    user = get_user_model().objects.create_user("audit-service@example.invalid")
    profile = Profile.objects.create(owner=user)
    service = ListingService.objects.create(name="Audit fixture", active=True)
    profile.services.add(service)
    profile.services.remove(service)

    key = f"{profile.pk}:{service.pk}"
    assert len(key) <= ActivityEvent._meta.get_field("record_key").max_length
    if not connection.features.has_native_uuid_field:
        key = key.replace("-", "")
    events = ActivityEvent.objects.filter(resource="profiles.profile_services", record_key=key)
    assert list(events.order_by("id").values_list("action", "record_key")) == [
        ("create", key), ("delete", key),
    ]
