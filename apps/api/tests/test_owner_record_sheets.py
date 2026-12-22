from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.accounts.models import ListingOnboarding, PlatformSettings
from apps.locations.agency_workflows import roster_limit
from apps.locations.models import (
    AgencyCapacityRequest,
    AgencyRosterEntry,
    Area,
    City,
    Country,
    MassageAgency,
    Region,
)
from apps.profiles.models import (
    ContentReport,
    ContentReportDecision,
    IntroductionTemplate,
    ListingService,
    Profile,
    ProfilePhoto,
    ProfileVideo,
)
from apps.profiles.tasks import purge_expired_trash
from apps.profiles.views import DraftSerializer, owner_drafts
from apps.subscriptions.models import (
    MembershipPlan,
    MembershipRate,
    MembershipReceipt,
    Subscription,
)
from config.staff_access import STAFF_SESSION


@pytest.mark.django_db
def test_reports_prioritize_review_and_record_reversible_decisions(owner_client):
    client, owner = owner_client
    listing = Profile.objects.create(owner=owner, display_name="Report fixture")
    report = ContentReport.objects.create(
        profile=listing,
        reason=ContentReport.Reason.CONSENT,
        details="Original <script> details",
    )
    ordinary = ContentReport.objects.create(
        profile=listing, reason=ContentReport.Reason.OTHER
    )
    archived = ContentReport.objects.create(
        reason=ContentReport.Reason.UNDERAGE, status=ContentReport.Status.RESOLVED
    )
    queue = reverse("admin:profiles_contentreport_changelist")
    url = reverse("admin:profiles_contentreport_change", args=[report.pk])

    page = client.get(queue)
    assert list(page.context["cl"].result_list) == [report, ordinary, archived]
    assert b"Original" not in page.content
    escort_queue = reverse("admin:profiles_profile_changelist")
    escort_link = f"{escort_queue}?id__exact={listing.pk}#manage-{listing.pk}"
    assert page.content.count(escort_link.encode()) == 2
    assert b'placeholder="Search"' in page.content
    page = client.get(
        queue,
        {"status__exact": "new", "reason__exact": "", "profile__id__exact": listing.pk},
    )
    assert list(page.context["cl"].result_list) == [report, ordinary]
    assert b"_changelist_filters=" in page.content
    assert list(
        client.get(queue, {"reason__exact": "underage"}).context["cl"].result_list
    ) == [archived]
    assert list(client.get(queue, {"q": "Original"}).context["cl"].result_list) == [
        report
    ]
    assert list(
        client.get(
            queue,
            {"q": "Report fixture", "reason__exact": "consent", "status__exact": "new"},
        )
        .context["cl"]
        .result_list
    ) == [report]
    detail = client.get(url, {"_changelist_filters": "reason__exact=consent"})
    assert detail.context["queue_url"] == f"{queue}?reason__exact=consent"
    assert b"Original &lt;script&gt; details" in detail.content
    assert b"Report submitted" in detail.content
    assert escort_link.encode() in detail.content

    client.handler.enforce_csrf_checks = True
    csrf = client.cookies["owner_csrftoken"].value
    headers = {"X-CSRFToken": csrf}
    assert client.post(url, {"revision": 0, "decision": "reviewing"}).status_code == 403
    assert (
        client.post(
            url,
            {"revision": 0, "decision": "resolved", "note": "No review"},
            headers=headers,
        ).status_code
        == 400
    )
    assert (
        client.post(
            url,
            {"revision": 0, "decision": "reviewing", "details": "Forged edit"},
            headers=headers,
        ).status_code
        == 302
    )
    first = ContentReportDecision.objects.get(report=report)
    assert first.actor == owner
    assert first.from_status == "new" and first.to_status == "reviewing"

    assert (
        client.post(
            url,
            {"revision": 0, "decision": "resolved", "note": "Stale"},
            headers=headers,
        ).status_code
        == 400
    )
    assert (
        client.post(
            url, {"revision": first.pk, "decision": "dismissed"}, headers=headers
        ).status_code
        == 400
    )
    assert (
        client.post(
            url,
            {"revision": first.pk, "decision": "resolved", "note": "Consent verified"},
            headers=headers,
        ).status_code
        == 302
    )
    resolved = report.decisions.first()
    assert resolved.note == "Consent verified"
    assert (
        client.post(
            url, {"revision": resolved.pk, "decision": "reviewing"}, headers=headers
        ).status_code
        == 302
    )
    reopened = report.decisions.first()
    assert (
        client.post(
            url,
            {
                "revision": reopened.pk,
                "decision": "dismissed",
                "note": "Duplicate report",
            },
            headers=headers,
        ).status_code
        == 302
    )
    report.refresh_from_db()
    listing.refresh_from_db()
    assert (
        report.status == "dismissed" and report.details == "Original <script> details"
    )
    assert listing.moderation_status == Profile.Moderation.DRAFT
    assert list(report.decisions.values_list("to_status", flat=True)) == [
        "dismissed",
        "reviewing",
        "resolved",
        "reviewing",
    ]
    assert b"Duplicate report" in client.get(url).content


@pytest.fixture
def owner_client(client, settings):
    settings.ROOT_URLCONF = "config.owner_urls"
    settings.ADMIN_EMAIL_DOMAINS = {"example.test"}
    owner = get_user_model().objects.create_superuser("owner@example.test", None)
    client.force_login(owner)
    session = client.session
    session[STAFF_SESSION] = str(owner.pk)
    session.save()
    client.cookies[settings.OWNER_SESSION_COOKIE_NAME] = session.session_key
    del client.cookies[settings.SESSION_COOKIE_NAME]
    return client, owner


@pytest.mark.django_db
def test_service_catalogue_filters_and_reversible_availability(owner_client):
    client, _ = owner_client
    queue = reverse("admin:profiles_listingservice_changelist")
    add = reverse("admin:profiles_listingservice_add")
    service = ListingService.objects.create(name="Catalogue service", active=True)
    inactive = ListingService.objects.create(name="Catalogue inactive")
    edit = reverse("admin:profiles_listingservice_change", args=[service.pk])

    filtered = client.get(queue, {"q": "Catalogue", "active__exact": "1"})
    assert list(filtered.context["cl"].result_list) == [service]
    assert b'id="changelist-filter"' not in filtered.content
    assert b"_changelist_filters=" in filtered.content
    assert list(
        client.get(queue, {"q": "Catalogue", "active__exact": "0"})
        .context["cl"]
        .result_list
    ) == [inactive]
    assert list(
        client.get(queue, {"q": "Catalogue", "active__exact": ""})
        .context["cl"]
        .result_list
    ) == [inactive, service]

    filter_context = {"_changelist_filters": "q=Catalogue&active__exact=1"}
    editor = client.get(add, filter_context)
    assert tuple(editor.context["adminform"].form.fields) == ("name", "active")
    assert editor.context["adminform"].form["active"].value() is False
    for url in (add, edit):
        assert (
            f'href="{queue}?q=Catalogue&amp;active__exact=1">Cancel</a>'.encode()
            in client.get(url, filter_context).content
        )

    assert (
        client.post(add, {"name": "Added service", "_save": "Save"}).status_code == 302
    )
    assert ListingService.objects.get(name="Added service").active is False
    assert client.post(edit, {"name": service.name, "_save": "Save"}).status_code == 302
    service.refresh_from_db()
    assert not service.active
    assert (
        client.post(
            edit, {"name": service.name, "active": "on", "_save": "Save"}
        ).status_code
        == 302
    )
    service.refresh_from_db()
    assert service.active


@pytest.mark.django_db
def test_default_introduction_opens_single_editor_and_validates_placeholders(
    owner_client,
):
    client, _ = owner_client
    template = IntroductionTemplate.objects.get()
    queue = reverse("admin:profiles_introductiontemplate_changelist")
    edit = reverse("admin:profiles_introductiontemplate_change", args=[template.pk])
    assert client.get(queue).url == edit

    editor = client.get(edit)
    assert editor.context["subtitle"] is None
    assert editor.content.count(b"<textarea") == 1
    assert b"<code>{name}</code>" in editor.content
    overview = reverse("admin:index")
    assert f'href="{overview}">Cancel</a>'.encode() in editor.content
    assert (
        client.get(reverse("admin:profiles_introductiontemplate_add")).status_code
        == 403
    )

    invalid = client.post(edit, {"text": "Meet {owner.email}.", "_save": "Save"})
    assert invalid.status_code == 200
    assert "Include {name}" in invalid.context["adminform"].form.errors["text"][0]
    assert IntroductionTemplate.current_text() == template.text

    assert (
        client.post(
            edit, {"text": "Meet {name} in {town}.", "_save": "Save"}
        ).status_code
        == 302
    )
    assert IntroductionTemplate.current_text() == "Meet {name} in {town}."


@pytest.mark.django_db
def test_place_sheet_preserves_market_and_agency_review_rules(owner_client):
    client, _ = owner_client
    countries = reverse("admin:locations_country_changelist")
    add = client.get(reverse("admin:locations_country_add"))
    assert add.context["adminform"].form["enabled"].value() is False
    country = Country.objects.create(code="XZ", name="Test market", currency="USD")
    region = Region.objects.create(name="Test region", country=country)
    city = City.objects.create(name="Test city", region=region)
    agency = MassageAgency.objects.create(
        name="Before review", city=city, approved=True
    )

    sheet = client.get(countries, {"q": "XZ"})
    assert b'id="changelist-filter"' not in sheet.content
    assert b'id="toolbar"' not in sheet.content
    assert b"Delete this country?" in sheet.content
    blocked = client.post(
        reverse("admin:locations_country_delete", args=[country.pk]),
        {"_sheet_delete": "1"},
    )
    assert blocked.url == countries
    assert Country.objects.filter(pk=country.pk).exists()

    edit = reverse("admin:locations_massageagency_change", args=[agency.pk])
    assert (
        client.post(
            edit,
            {"name": "Changed text", "city": city.pk, "approved": "on", "_save": "1"},
        ).status_code
        == 302
    )
    agency.refresh_from_db()
    assert agency.name == "Changed text"
    assert not agency.approved


@pytest.mark.django_db
def test_country_picker_and_places_workspace(owner_client):
    client, owner = owner_client
    queue = reverse("admin:locations_country_changelist")
    add = reverse("admin:locations_country_add")
    editor = client.get(add)
    continents = [
        label for label, _ in editor.context["adminform"].form["code"].field.choices
    ]
    assert continents[1:] == ["Africa", "Americas", "Europe", "Asia", "Oceania"]
    assert client.post(add, {"code": "ZZ", "currency": "KES"}).status_code == 200
    assert (
        client.post(
            add,
            {
                "code": "GH",
                "name": "Forged",
                "currency": "ghs",
                "enabled": "on",
                "listed_in_directory": "on",
                "_save": "Save",
            },
        ).status_code
        == 302
    )
    country = Country.objects.get(pk="GH")
    assert (country.name, country.currency) == ("Ghana", "GHS")
    assert not country.enabled and not country.listed_in_directory
    assert b'value="GH"' not in client.get(add).content

    actions = reverse("admin:locations_country_places", args=[country.pk])
    assert client.get(actions).status_code == 405
    other = Country.objects.create(code="XZ", name="Other country", currency="USD")
    outside = Region.objects.create(country=other, name="Outside")
    assert (
        client.post(
            actions, {"action": "city", "region": outside.pk, "city-name": "Invalid"}
        ).status_code
        == 404
    )

    assert (
        client.post(
            actions, {"action": "region", "region-name": "Greater Accra"}
        ).status_code
        == 302
    )
    region = country.regions.get()
    assert (
        client.post(
            actions, {"action": "city", "region": region.pk, "city-name": "Accra"}
        ).status_code
        == 302
    )
    city = region.cities.get()
    scope = {"region": region.pk, "city": city.pk}
    assert (
        client.post(
            actions, {**scope, "action": "location", "area-name": "Osu"}
        ).status_code
        == 302
    )
    location = city.areas.get()
    scope["location"] = location.pk
    sibling = Area.objects.create(city=city, name="Labone")
    assert (
        client.post(
            actions,
            {
                **scope,
                "action": "area",
                "area-name": "Oxford Street",
                "area-parent": sibling.pk,
            },
        ).status_code
        == 302
    )
    area = city.areas.get(name="Oxford Street")
    assert area.publicly_visible and area.parent_id == location.pk
    panel = client.get(queue, {"places": country.pk, **scope})
    assert b"Locations in Accra" in panel.content
    assert b'popovertarget="area-state"' in panel.content
    for visibility, expected in (("visible", True), ("hidden", False)):
        filtered = client.get(queue, {"places": country.pk, **scope, "visibility": visibility, "neighbourhood": "oxf"})
        assert (b"Oxford Street" in filtered.content) == expected
    groups = panel.context["places"]["groups"]
    assert [
        (
            group["location"]["object"].name,
            [row["object"].name for row in group["children"]],
        )
        for group in groups
    ] == [
        ("Labone", []),
        ("Osu", ["Oxford Street"]),
    ]
    other_region = country.regions.create(name="Ashanti")
    other_city = other_region.cities.create(name="Kumasi")
    assert other_city not in panel.context["places"]["cities"]
    assert "groups" in panel.context["places"]
    assert not client.get(queue, {"places": country.pk}).context["places"]["groups"]

    client.handler.enforce_csrf_checks = True
    headers = {"X-CSRFToken": client.cookies["owner_csrftoken"].value}
    assert (
        client.post(actions, {**scope, "action": "reject", "area": area.pk}).status_code
        == 403
    )
    assert (
        client.post(
            actions, {**scope, "action": "reject", "area": area.pk}, headers=headers
        ).status_code
        == 302
    )
    assert not Area.objects.visible().filter(pk=area.pk).exists()
    assert (
        client.post(
            actions, {**scope, "action": "approve", "area": area.pk}, headers=headers
        ).status_code
        == 302
    )
    assert Area.objects.visible().filter(pk=area.pk).exists()
    assert (
        client.post(
            actions,
            {
                **scope,
                "location": sibling.pk,
                "action": "delete",
                "place_kind": "area",
                "area": area.pk,
            },
            headers=headers,
        ).status_code
        == 404
    )

    # Preserve linked records and allow deletion after the link has been removed.
    profile = Profile.objects.create(
        owner=owner, city=city, display_name="Place fixture"
    )
    profile.nearby_areas.add(area)
    delete = {**scope, "action": "delete", "place_kind": "area", "area": area.pk}
    assert client.post(actions, delete, headers=headers).status_code == 302
    assert Area.objects.filter(pk=area.pk).exists()
    profile.nearby_areas.remove(area)
    assert client.post(actions, delete, headers=headers).status_code == 302
    assert not Area.objects.filter(pk=area.pk).exists()

    city_url = reverse("admin:locations_city_change", args=[city.pk])
    edit = client.get(city_url, {"from_countries": "1"})
    assert edit.context["cancel_url"].endswith("#places-GH")
    assert edit.context["cancel_url"].startswith(queue)


@pytest.mark.django_db
def test_subscription_editor_changes_status_without_changing_original_term(
    owner_client,
):
    client, owner = owner_client
    country = Country.objects.create(code="XZ", name="Test market", currency="USD")
    starts = timezone.now()
    ends = starts + timedelta(days=7)
    subscription = Subscription.objects.create(
        owner=owner, country=country, starts_at=starts, ends_at=ends
    )
    edit = reverse("admin:subscriptions_subscription_change", args=[subscription.pk])
    assert list(client.get(edit).context["adminform"].form.fields) == ["status"]
    assert (
        client.post(
            edit,
            {
                "status": "cancelled",
                "country": "ZZ",
                "ends_at_0": "2030-01-01",
                "_save": "1",
            },
        ).status_code
        == 302
    )
    subscription.refresh_from_db()
    assert subscription.status == Subscription.Status.CANCELLED
    assert (subscription.country, subscription.starts_at, subscription.ends_at) == (
        country,
        starts,
        ends,
    )


@pytest.mark.django_db
def test_subscription_add_uses_native_dates_and_filters_terms_by_effective_status(owner_client):
    client, owner = owner_client
    now = timezone.now()
    country = Country.objects.create(code="XZ", name="Test market", currency="KES")
    plan = MembershipPlan.objects.create(name="Term plan", slug="term-plan")
    MembershipRate.objects.create(plan=plan, country=country, amount=500, duration_days=7)
    add = reverse("admin:subscriptions_subscription_add")
    listing = reverse("admin:subscriptions_subscription_changelist")
    form = client.get(add)
    assert b'type="date"' in form.content and b'type="time"' in form.content
    assert b"Cancel" in form.content
    start = now + timedelta(days=1)
    end = now + timedelta(days=8)
    values = {
        "owner": owner.pk, "country": country.code, "plan": plan.pk, "status": "pending",
        "starts_at_0": start.strftime("%Y-%m-%d"), "starts_at_1": "09:00",
        "ends_at_0": end.strftime("%Y-%m-%d"), "ends_at_1": "09:00", "_save": "1",
    }
    assert b"Choose an end time after the start time." in client.post(
        add, {**values, "ends_at_0": values["starts_at_0"]},
    ).content
    assert client.post(add, values).status_code == 302
    pending = Subscription.objects.get()
    active = Subscription.objects.create(
        owner=owner, country=country, plan=plan, starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=3), status="active",
    )
    expired = Subscription.objects.create(
        owner=owner, country=country, plan=plan, starts_at=now - timedelta(days=10),
        ends_at=now - timedelta(days=1), status="active",
    )
    for state, term in (("pending", pending), ("active", active), ("expired", expired)):
        result = client.get(listing, {"state": state})
        assert list(result.context["cl"].result_list) == [term]
        assert f'data-state="{state}"'.encode() in result.content
    expired.refresh_from_db()
    assert expired.status == "active"


@pytest.mark.django_db
def test_media_review_actions_leave_draft_media_private(owner_client):
    client, owner = owner_client
    profile = Profile.objects.create(owner=owner)
    photo = ProfilePhoto.objects.create(
        profile=profile,
        kind=ProfilePhoto.Kind.MAIN,
        consented_at=timezone.now(),
        data=b"",
    )
    video = ProfileVideo.objects.create(
        profile=profile, title="Test video", consented_at=timezone.now(), data=b""
    )
    profiles = reverse("admin:profiles_profile_changelist")
    page = client.get(profiles)
    assert b"New!" in page.content
    assert b'data-status="pending"' in page.content
    assert b"<video controls playsinline" in page.content

    owner.date_joined = timezone.now() - timedelta(days=8)
    owner.save(update_fields=["date_joined"])
    page = client.get(profiles)
    assert b"New!" not in page.content
    assert b"data-pending-media>Media pending" in page.content
    queue_page = client.get(profiles, {"queue": "media", "q": owner.email})
    assert b'data-status="pending"' in queue_page.content
    assert b'aria-current="page">Media to review' in queue_page.content
    assert b'id="changelist-filter"' not in queue_page.content

    client.handler.enforce_csrf_checks = True
    csrf = client.cookies["owner_csrftoken"].value
    for item, kind in ((photo, "photo"), (video, "video")):
        queue = reverse(f"admin:profiles_profile{kind}_changelist")
        assert f'href="{queue}"'.encode() not in page.content
        assert client.get(queue).url == profiles
        detail = reverse(f"admin:profiles_profile{kind}_change", args=[item.pk])
        assert client.get(detail).url == f"{profiles}?id__exact={profile.pk}"
        review = reverse(f"admin:profile-{kind}-review", args=[item.pk])
        assert client.get(review).status_code == 405
        assert client.post(review, {"status": "approved"}).status_code == 403
        for decision in (ProfileVideo.Status.REJECTED, ProfileVideo.Status.APPROVED):
            result = client.post(
                review,
                {"status": decision},
                headers={"X-CSRFToken": csrf, "Accept": "application/json"},
            )
            assert result.json() == {"status": decision, "label": decision.label}
            item.refresh_from_db()
            assert item.status == decision
            assert not type(item).published().filter(pk=item.pk).exists()

    assert b"data-pending-media hidden>Media pending" in client.get(profiles).content
    assert b'data-status="pending"' not in client.get(profiles, {"queue": "media"}).content


@pytest.mark.django_db
def test_escort_sheet_filters_paid_tiers_age_and_accepted_agency_rosters(owner_client):
    client, _ = owner_client
    country = Country.objects.create(code="XZ", name="Test market", currency="KES")
    city = City.objects.create(region=Region.objects.create(country=country, name="Region"), name="City")
    agency = MassageAgency.objects.create(city=city, name="Agency fixture")
    now = timezone.now()
    listing = reverse("admin:profiles_profile_changelist")

    for tier, age, roster_status in (
        ("regular", 22, AgencyRosterEntry.Status.INVITED),
        ("vip", 29, AgencyRosterEntry.Status.ACTIVE),
        ("vvip", 39, AgencyRosterEntry.Status.REMOVED),
    ):
        member = get_user_model().objects.create_user(f"{tier}@example.test")
        profile = Profile.objects.create(owner=member, city=city, display_name=f"{tier} fixture", declared_age=age)
        AgencyRosterEntry.objects.create(agency=agency, profile=profile, status=roster_status)
        plan = MembershipPlan.objects.create(slug=tier, name=tier.upper(), directory_tier="" if tier == "regular" else tier)
        Subscription.objects.create(
            owner=member, country=country, plan=plan, status=Subscription.Status.ACTIVE,
            starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=6),
        )
        rows = client.get(listing, {"tier": tier}).context["cl"].result_list
        assert list(rows) == [profile]

    page = client.get(listing)
    for badge in ("regular", "vip", "vvip", "agency"):
        assert f'data-tier="{badge}"'.encode() in page.content
    assert b"Filter Declared age" in page.content
    assert b"Filter Membership" in page.content
    assert b"Filter Location" in page.content
    assert b"Filter Gender" in page.content
    assert [row.display_name for row in client.get(listing, {"tier": "agency", "age_band": "25-34"}).context["cl"].result_list] == ["vip fixture"]
    assert not client.get(listing, {"tier": "agency", "age_band": "18-24"}).context["cl"].result_count


@pytest.mark.django_db
def test_escort_trash_restores_profile_before_deadline_and_removes_it_after(owner_client):
    staff, _ = owner_client
    member = get_user_model().objects.create_user("trash-profile@example.test")
    country = Country.objects.create(code="XZ", name="Trash market", enabled=True, currency="KES")
    city = City.objects.create(region=Region.objects.create(country=country, name="Region"), name="City")
    profile = Profile.objects.create(owner=member, city=city, display_name="Trash fixture", paused=False)
    photo = ProfilePhoto.objects.create(profile=profile, kind=ProfilePhoto.Kind.MAIN, consented_at=timezone.now(), data=b"")
    ListingOnboarding.objects.create(owner=member, step=5)
    trash = reverse("admin:profile-trash")
    restore = reverse("admin:profile-trash-restore", args=["profile", profile.pk])
    remove = reverse("admin:profile-hold", args=[profile.pk, "trash"])
    assert staff.get(remove).status_code == 405
    assert staff.post(remove).status_code == 302
    assert b"Trash fixture" in staff.get(trash).content
    assert b"Trash fixture" not in staff.get(reverse("admin:profiles_profile_changelist")).content
    with override_settings(ROOT_URLCONF="config.urls"):
        browser = Client()
        browser.force_login(member)
        assert browser.get("/api/v1/auth/session/").json()["account"]["profile_in_trash"]
        assert browser.get("/api/v1/profile/me/").json() is None
        assert browser.get(f"/api/v1/profile/me/photos/{photo.pk}/").status_code == 404
        assert browser.put("/api/v1/profile/me/", {"display_name": "Another profile"}, content_type="application/json").status_code == 409
    assert staff.get(restore).status_code == 405
    assert staff.post(restore).status_code == 302
    profile.refresh_from_db()
    assert profile.trashed_at is None and profile.paused
    assert ProfilePhoto.objects.filter(pk=photo.pk).exists()
    assert staff.post(remove).status_code == 302
    Profile.objects.filter(pk=profile.pk).update(trashed_at=timezone.now() - timedelta(days=29))
    purge_expired_trash()
    assert Profile.objects.filter(pk=profile.pk).exists()
    Profile.objects.filter(pk=profile.pk).update(trashed_at=timezone.now() - timedelta(days=30))
    assert staff.post(restore).status_code == 404
    purge_expired_trash()
    assert not Profile.objects.filter(pk=profile.pk).exists()
    assert not ProfilePhoto.objects.filter(pk=photo.pk).exists()
    assert not ListingOnboarding.objects.filter(owner=member).exists()
    assert get_user_model().objects.filter(pk=member.pk).exists()


@pytest.mark.django_db
def test_self_deleted_account_is_restorable_and_preserves_detached_receipts(owner_client):
    staff, _ = owner_client
    member = get_user_model().objects.create_user("trash-account@example.test")
    country = Country.objects.create(code="XZ", name="Test market", enabled=True, currency="KES")
    city = City.objects.create(region=Region.objects.create(country=country, name="Region"), name="City")
    Profile.objects.create(owner=member, display_name="Account trash fixture", paused=False, city=city)
    agency = MassageAgency.objects.create(owner=member, city=city, name="Agency fixture", approved=True)
    now = timezone.now()
    term = Subscription.objects.create(owner=member, country=country, starts_at=now, ends_at=now + timedelta(days=7))
    receipt = MembershipReceipt.objects.create(subscription=term, reference="TRASH-QA", amount=500, term_days=7)
    extra = AgencyCapacityRequest.objects.create(
        agency=agency, term=term, requested_limit=14, quoted_amount=1200, currency="KES",
        status="paid", paid_at=now, payment_reference="EXTRA-QA",
    )
    restore = reverse("admin:profile-trash-restore", args=["account", member.pk])
    browser, other_browser = Client(enforce_csrf_checks=True), Client()
    browser.force_login(member)
    other_browser.force_login(member)
    with override_settings(ROOT_URLCONF="config.urls"):
        csrf = browser.get("/api/v1/auth/session/").json()["csrf_token"]
        url = "/api/v1/auth/delete-account/"
        assert browser.post(url, {"email": member.email}, content_type="application/json").status_code == 403
        headers = {"content_type": "application/json", "HTTP_X_CSRFTOKEN": csrf}
        assert browser.post(url, {"email": "another@example.test"}, **headers).status_code == 400
        assert browser.post(url, {"email": member.email}, **headers).status_code == 204
        assert browser.get("/api/v1/auth/session/").json()["account"] is None
    assert b"trash-account@example.test" in staff.get(reverse("admin:profile-trash")).content
    assert staff.post(restore).status_code == 302
    member.refresh_from_db()
    agency.refresh_from_db()
    assert member.is_active and member.trashed_at is None
    assert member.profile.paused and not agency.approved
    with override_settings(ROOT_URLCONF="config.urls"):
        assert other_browser.get("/api/v1/auth/session/").json()["account"] is None
    get_user_model().objects.filter(pk=member.pk).update(is_active=False, trashed_at=now - timedelta(days=31))
    purge_expired_trash()
    assert not get_user_model().objects.filter(pk=member.pk).exists()
    term.refresh_from_db()
    receipt.refresh_from_db()
    assert term.owner_id is None and term.status == "cancelled"
    assert receipt.recorded_method and receipt.reference == "TRASH-QA"
    extra.refresh_from_db()
    assert extra.agency_id is None and extra.term_id == term.pk and extra.quoted_amount == 1200
    assert b"EXTRA-QA" in staff.get(reverse("admin:subscriptions_subscription_change", args=[term.pk])).content
    results = staff.get(reverse("admin:subscriptions_subscription_changelist"), {"q": "EXTRA-QA"})
    assert list(results.context["cl"].result_list) == [term]
    for model, obj in (("subscription", term), ("membershipreceipt", receipt)):
        page = staff.get(reverse(f"admin:subscriptions_{model}_changelist"))
        assert page.status_code == 200 and b"Deleted account" in page.content
        assert staff.get(reverse(f"admin:subscriptions_{model}_change", args=[obj.pk])).status_code == 200
    assert not MassageAgency.objects.filter(pk=agency.pk).exists()


@pytest.mark.django_db
def test_profile_manage_shows_applicable_actions_and_restores_profile(owner_client):
    client, _ = owner_client
    member = get_user_model().objects.create_user("member@example.test")
    profile = Profile.objects.create(owner=member)
    listing = reverse("admin:profiles_profile_changelist")
    selection = f"{listing}?id__exact={profile.pk}"

    def action(decision):
        return reverse("admin:profile-hold", args=[profile.pk, decision])

    page = client.get(selection)
    assert b'class="profile-access"' not in page.content
    assert b"Resume profile" not in page.content
    assert b"Suspend profile" in page.content
    assert b"Publish profile" in page.content
    assert b"Approve the listing content before publishing." in page.content
    assert b"The listing needs a city or town." in page.content
    assert b"The member needs to verify their email address." in page.content
    assert b"The member needs to give publication consent." in page.content
    assert action("resume").encode() not in page.content
    assert f'aria-controls="confirm-{profile.pk}-record-age"'.encode() in page.content
    assert (
        f'aria-controls="confirm-{profile.pk}-record-identity"'.encode() in page.content
    )
    assert client.get(action("record-age")).status_code == 405
    response = client.post(
        action("record-age"),
        {"_manage_mode": "quick"},
        headers={"Referer": f"http://testserver{selection}"},
    )
    assert response.url == f"{selection}#quick-manage-{profile.pk}"
    profile.refresh_from_db()
    assert profile.age_verified_at and not profile.identity_verified_at

    assert client.post(action("record-identity")).status_code == 302
    verified_page = client.get(selection)
    for decision in ("record-age", "record-identity"):
        assert (
            f'aria-controls="confirm-{profile.pk}-{decision}"'.encode()
            not in verified_page.content
        )

    assert client.post(action("clear-age")).status_code == 302
    profile.refresh_from_db()
    assert not profile.age_verified_at and profile.identity_verified_at

    assert client.post(action("suspend")).status_code == 302
    page = client.get(selection)
    assert f'aria-controls="confirm-{profile.pk}-suspend"'.encode() not in page.content
    assert f'aria-controls="confirm-{profile.pk}-reactivate"'.encode() in page.content
    assert b"Return to review" in page.content
    assert f"data-publication-id=\"{profile.pk}\"".encode() in client.get(
        listing, {"queue": "restricted"}
    ).content
    assert client.post(action("review")).status_code == 302
    profile.refresh_from_db()
    assert profile.moderation_status == Profile.Moderation.PENDING
    pending_page = client.get(selection)
    assert action("approve").encode() in pending_page.content
    assert action("reject").encode() in pending_page.content
    assert action("resume").encode() not in pending_page.content


@pytest.mark.django_db
def test_manual_membership_payment_can_publish_an_approved_profile(owner_client):
    client, _ = owner_client
    country = Country.objects.create(
        code="XZ", name="Test market", currency="KES", enabled=True
    )
    region = Region.objects.create(country=country, name="Test region")
    city = City.objects.create(region=region, name="Test city")
    plan = MembershipPlan.objects.create(
        slug="payment-test", name="Test plan", published=True
    )
    rate = MembershipRate.objects.create(
        plan=plan, country=country, duration_days=7, amount="500", published=True
    )
    now = timezone.now()
    member = get_user_model().objects.create_user(
        "manual-member@example.test",
        is_active=False,
        email_verified_at=now,
        adult_policy_acknowledged_at=now,
    )
    profile = Profile.objects.create(age_verified_at=timezone.now(), identity_verified_at=timezone.now(),
        owner=member,
        city=city,
        display_name="Test profile",
        moderation_status=Profile.Moderation.APPROVED,
    )
    listing = reverse("admin:profiles_profile_changelist")
    publish = reverse("admin:profile-hold", args=[profile.pk, "publish"])
    fields = {
        "manual-rate": rate.pk,
        "manual-reference": " test-till-001 ",
        "manual-amount": "500.00",
        "manual-paid_at": (now - timedelta(minutes=5)).isoformat(),
    }
    page = client.get(listing)
    assert b">Escorts</h1>" in page.content
    assert b"Resume profile" not in page.content
    assert b"Publish profile" in page.content
    assert b"Record payment" in page.content
    assert client.get(publish).status_code == 405

    client.handler.enforce_csrf_checks = True
    csrf = client.cookies["owner_csrftoken"].value
    headers = {"X-CSRFToken": csrf, "Accept": "application/json"}
    assert client.post(publish, fields).status_code == 403
    assert client.post(publish, fields, headers=headers).status_code == 400
    assert not MembershipReceipt.objects.exists()

    profile.publication_consent = True
    profile.save(update_fields=["publication_consent"])
    assert (
        client.post(
            publish, {**fields, "manual-amount": "400"}, headers=headers
        ).status_code
        == 400
    )
    assert not Subscription.objects.exists()

    photo = ProfilePhoto.objects.create(
        profile=profile, kind=ProfilePhoto.Kind.MAIN, consented_at=now, data=b""
    )
    assert client.post(publish, fields, headers=headers).status_code == 200
    member.refresh_from_db()
    assert member.is_active
    receipt = MembershipReceipt.objects.get()
    assert (receipt.reference, receipt.amount, receipt.currency, receipt.term_days) == (
        "TEST-TILL-001",
        500,
        "KES",
        7,
    )
    assert receipt.subscription.owner == member
    assert receipt.subscription.ends_at - receipt.subscription.starts_at == timedelta(
        days=7
    )
    draft = DraftSerializer(owner_drafts().get(pk=profile.pk)).data
    assert draft["active_membership"] and draft["photos_pending_review"]
    assert draft["main_photo_status"] == "pending" and not draft["published"]
    assert draft["paid_plan"] == {
        "slug": receipt.subscription.plan.slug,
        "name": receipt.subscription.plan.name,
        "country": country.code,
        "days": 7,
        "amount": "500.00",
        "currency": "KES",
    }
    client.post(
        reverse("admin:profile-photo-review", args=[photo.pk]),
        {"status": "approved"},
        headers=headers,
    )
    assert Profile.objects.published().filter(pk=profile.pk).exists()

    client.post(
        reverse("admin:profile-hold", args=[profile.pk, "pause"]), headers=headers
    )
    assert not Profile.objects.published().filter(pk=profile.pk).exists()
    assert client.post(publish, {}, headers=headers).status_code == 200
    assert Profile.objects.published().filter(pk=profile.pk).exists()
    assert MembershipReceipt.objects.count() == 1
    renewal_action = reverse("admin:profile-hold", args=[profile.pk, "record-payment"])
    assert b"Record renewal" in client.get(listing).content
    assert client.post(renewal_action, fields, headers=headers).status_code == 400
    renewal_fields = {**fields, "manual-reference": "test-till-002", "manual-method": "Till"}
    assert client.post(renewal_action, renewal_fields, headers=headers).status_code == 200
    renewal = MembershipReceipt.objects.get(reference="TEST-TILL-002").subscription
    assert renewal.starts_at == receipt.subscription.ends_at
    assert renewal.ends_at - renewal.starts_at == timedelta(days=7)
    subscriptions = reverse("admin:subscriptions_subscription_changelist")
    first_payment = client.get(subscriptions, {"state": "active", "q": receipt.reference})
    assert list(first_payment.context["cl"].result_list) == [receipt.subscription]
    scheduled = client.get(subscriptions, {"state": "scheduled", "q": "TEST-TILL-002"})
    assert list(scheduled.context["cl"].result_list) == [renewal]
    assert b'data-state="scheduled"' in scheduled.content
    receipt_url = reverse("admin:subscriptions_membershipreceipt_change", args=[renewal.receipt.pk])
    assert f'href="{receipt_url}"><code>TEST-TILL-002</code></a>'.encode() in scheduled.content
    assert b"Renewal" in scheduled.content
    preview = reverse("admin:receipt_image", args=[renewal.receipt.pk])
    detail = client.get(receipt_url)
    assert preview.encode() in detail.content and b"M-Pesa Till" in detail.content
    assert Client().get(preview).status_code == 302
    image = client.get(preview)
    assert image["Content-Type"] == "image/png"
    assert "no-store" in image["Cache-Control"]
    assert b"".join(image.streaming_content).startswith(b"\x89PNG")
    updated = DraftSerializer(owner_drafts().get(pk=profile.pk)).data
    assert updated["membership_ends_at"] == DraftSerializer().fields["membership_ends_at"].to_representation(renewal.ends_at)
    status_url = reverse("admin:profile-publication-status")
    row = client.get(status_url, {"id": str(profile.pk)}).json()["profiles"][str(profile.pk)]
    assert row["live"] and parse_datetime(row["ends_at"]) == renewal.ends_at
    assert client.post(reverse("admin:profile-hold", args=[profile.pk, "pause"]), headers=headers).status_code == 302
    row = client.get(status_url, {"id": str(profile.pk)}).json()["profiles"][str(profile.pk)]
    assert row == {"label": "Unpublished", "live": False, "ends_at": None, "paused": True, "membership": True}
    assert b"Publish profile" in client.get(reverse("admin:profile-manage-panel", args=[profile.pk])).content

    other = get_user_model().objects.create_user(
        "other-member@example.test",
        email_verified_at=now,
        adult_policy_acknowledged_at=now,
    )
    other_profile = Profile.objects.create(
        age_verified_at=now, identity_verified_at=now,
        owner=other,
        city=city,
        display_name="Other profile",
        publication_consent=True,
        moderation_status=Profile.Moderation.APPROVED,
    )
    other_publish = reverse("admin:profile-hold", args=[other_profile.pk, "publish"])
    result = client.post(other_publish, fields, headers=headers)
    assert result.status_code == 400
    assert "already been recorded" in result.json()["error"]
    assert MembershipReceipt.objects.count() == Subscription.objects.count() == 2
    assert not Profile.objects.published().filter(pk=other_profile.pk).exists()


@pytest.mark.django_db
def test_publication_override_activates_account_waits_for_photo_and_can_be_reversed(
    owner_client,
):
    client, _ = owner_client
    now = timezone.now()
    country = Country.objects.create(
        code="XZ", name="Test market", currency="KES", enabled=True
    )
    city = City.objects.create(
        region=Region.objects.create(country=country, name="Test region"),
        name="Test city",
    )
    member = get_user_model().objects.create_user(
        "override-member@example.test",
        is_active=False,
        email_verified_at=now,
        adult_policy_acknowledged_at=now,
    )
    profile = Profile.objects.create(age_verified_at=timezone.now(), identity_verified_at=timezone.now(),
        owner=member,
        city=city,
        display_name="Test profile",
        publication_consent=True,
        moderation_status=Profile.Moderation.APPROVED,
    )
    photo = ProfilePhoto.objects.create(
        profile=profile, kind=ProfilePhoto.Kind.MAIN, consented_at=now, data=b""
    )

    def hold(decision, data=None):
        return client.post(
            reverse("admin:profile-hold", args=[profile.pk, decision]),
            data or {},
            headers={"Accept": "application/json"},
        )

    missing_plan = hold("publish", {"publication_mode": "override"})
    assert missing_plan.status_code == 400
    assert "select a plan for this market" in missing_plan.json()["error"]
    plan = MembershipPlan.objects.create(name="VIP", slug="vip", directory_tier="vip", published=True)
    rate = MembershipRate.objects.create(plan=plan, country=country, duration_days=30, amount=3000, published=True)
    ListingOnboarding.objects.create(owner=member, country=country, rate=rate)
    before_publish = timezone.now()
    assert hold("publish", {"publication_mode": "override"}).status_code == 200
    member.refresh_from_db()
    profile.refresh_from_db()
    assert member.is_active
    assert profile.publication_payment_override and not profile.paused
    ends_at = profile.publication_override_ends_at
    assert before_publish + timedelta(days=30) <= ends_at <= timezone.now() + timedelta(days=30)
    assert hold("publish", {"publication_mode": "override"}).status_code == 200
    profile.refresh_from_db()
    assert profile.publication_override_ends_at == ends_at
    draft = DraftSerializer(owner_drafts().get(pk=profile.pk)).data
    assert draft["publication_override_ends_at"] and not draft["active_membership"]
    assert not Subscription.objects.exists() and not MembershipReceipt.objects.exists()
    assert not Profile.objects.published().filter(pk=profile.pk).exists()

    assert hold("suspend").status_code == 302
    assert hold("reactivate").status_code == 302
    profile.refresh_from_db()
    assert (
        profile.moderation_status == Profile.Moderation.APPROVED and not profile.paused
    )

    client.post(
        reverse("admin:profile-photo-review", args=[photo.pk]), {"status": "approved"}
    )
    assert Profile.objects.published().filter(pk=profile.pk).exists()
    assert not Profile.objects.published(at=ends_at).filter(pk=profile.pk).exists()
    assert not Profile.objects.published(tier="vip").filter(pk=profile.pk).exists()
    assert hold("pause").status_code == 302
    assert not Profile.objects.published().filter(pk=profile.pk).exists()
    assert hold("resume").status_code == 302
    assert Profile.objects.published().filter(pk=profile.pk).exists()
    assert hold("unpublish").status_code == 302
    profile.refresh_from_db()
    assert profile.paused and not profile.publication_payment_override
    assert profile.publication_override_ends_at is None
    assert not Profile.objects.published().filter(pk=profile.pk).exists()

    assert hold("publish", {"publication_mode": "override"}).status_code == 200
    profile.refresh_from_db()
    previous_end = profile.publication_override_ends_at
    assert b"Record renewal" in client.get(reverse("admin:profiles_profile_changelist")).content
    payment = {
        "manual-rate": rate.pk,
        "manual-reference": "authorized-listing-renewal",
        "manual-amount": "3000.00",
        "manual-paid_at": now.isoformat(),
    }
    assert hold("record-payment", payment).status_code == 200
    receipt = MembershipReceipt.objects.get(reference="AUTHORIZED-LISTING-RENEWAL")
    assert receipt.term_days == 30
    assert receipt.subscription.ends_at == previous_end + timedelta(days=30)
    draft = DraftSerializer(owner_drafts().get(pk=profile.pk)).data
    assert draft["published"] and draft["active_membership"] and not draft["publication_payment_override"]
    assert draft["membership_ends_at"] == DraftSerializer().fields["membership_ends_at"].to_representation(receipt.subscription.ends_at)
    assert hold("record-payment", payment).status_code == 400
    assert MembershipReceipt.objects.count() == 1


@pytest.mark.django_db
def test_confirmed_membership_publishes_an_approved_profile_after_photo_review(
    owner_client,
):
    client, _ = owner_client
    now = timezone.now()
    country = Country.objects.create(code="XZ", name="Test market", currency="KES")
    city = City.objects.create(
        region=Region.objects.create(country=country, name="Test region"),
        name="Test city",
    )
    member = get_user_model().objects.create_user(
        "automatic-member@example.test",
        email_verified_at=now,
        adult_policy_acknowledged_at=now,
    )
    profile = Profile.objects.create(age_verified_at=timezone.now(), identity_verified_at=timezone.now(),
        owner=member,
        city=city,
        display_name="Approved fixture",
        publication_consent=True,
        paused=False,
        moderation_status=Profile.Moderation.APPROVED,
    )
    photo = ProfilePhoto.objects.create(
        profile=profile, kind=ProfilePhoto.Kind.MAIN, consented_at=now, data=b""
    )
    publish = reverse("admin:profile-hold", args=[profile.pk, "publish"])
    headers = {"Accept": "application/json"}
    blocked = client.post(publish, {"publication_mode": "override"}, headers=headers)
    assert blocked.status_code == 400
    assert blocked.json()["error"] == "The market for Test market is closed."

    country.enabled = True
    country.save(update_fields=["enabled"])
    assert (
        "no active membership" in client.post(publish, headers=headers).json()["error"]
    )
    plan = MembershipPlan.objects.create(
        name="Individual plan", slug="confirmed-payment"
    )
    Subscription.objects.create(
        owner=member,
        country=country,
        plan=plan,
        status="active",
        starts_at=now,
        ends_at=now + timedelta(days=7),
    )
    assert not Profile.objects.published().filter(pk=profile.pk).exists()
    client.post(
        reverse("admin:profile-photo-review", args=[photo.pk]), {"status": "approved"}
    )
    assert Profile.objects.published().filter(pk=profile.pk).exists()
    client.post(reverse("admin:profile-hold", args=[profile.pk, "unpublish"]))
    assert not Profile.objects.published().filter(pk=profile.pk).exists()
    assert client.post(publish, headers=headers).status_code == 200
    assert Profile.objects.published().filter(pk=profile.pk).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("use_paybill", [False, "00123456", "CXMN#"])
def test_till_submission_requires_owner_confirmation_and_extends_membership(owner_client, settings, use_paybill):
    from types import ModuleType

    from apps.subscriptions.models import OfflinePaymentSubmission
    from config.owner_urls import urlpatterns as owner_patterns
    from config.urls import urlpatterns as public_patterns

    urls = ModuleType("billing_test_urls")
    urls.urlpatterns = [*owner_patterns, *public_patterns]
    settings.ROOT_URLCONF = urls
    owner, _ = owner_client
    country, _ = Country.objects.update_or_create(
        code="KE", defaults={"name": "Kenya", "currency": "KES", "enabled": True, "listed_in_directory": True}
    )
    city = City.objects.create(region=Region.objects.create(country=country, name="Till region"), name="Till city")
    member = get_user_model().objects.create_user("till-member@example.test")
    profile = Profile.objects.create(owner=member, city=city, display_name="Till fixture")
    now = timezone.now()
    plan = MembershipPlan.objects.create(
        slug="till-fixture", name="Till plan", published=True, discount_percent=20,
        offer_starts_at=now - timedelta(days=1), offer_ends_at=now + timedelta(days=1),
    )
    rate = MembershipRate.objects.create(plan=plan, country=country, duration_days=7, amount=500, published=True)
    term = Subscription.objects.create(
        owner=member, country=country, plan=plan, status=Subscription.Status.ACTIVE,
        starts_at=now - timedelta(days=3), ends_at=now + timedelta(days=4),
    )
    MembershipReceipt.objects.create(subscription=term, reference="INITIALTILL", amount=500, paid_at=now, term_days=7)
    billing = reverse("admin:billing")
    checkout = "/api/v1/billing/me/mpesa-till/"
    selection = {"plan": plan.slug, "country": "KE", "days": 7}
    data = {**selection, "reference": "renewaltill", "till": "123456", "amount": "400.00"}

    customer = Client(enforce_csrf_checks=True)
    customer.force_login(member)
    assert customer.get(checkout, selection).json() == {"method": None}
    assert customer.get(billing).status_code == 302
    assert owner.post(billing, {"mpesa_enabled": "on", "mpesa_till": "invalid"}).status_code == 200
    assert owner.post(billing, {"mpesa_enabled": "on", "mpesa_till": "123456"}).status_code == 302
    assert customer.get(checkout, selection).json()["method"] == {"till": "123456", "amount": "400.00", "currency": "KES"}
    if use_paybill:
        setup = {"action": "save-paybill", "paybill_number": "303030", "paybill_enabled": "on"}
        assert owner.post(billing, setup).status_code == 200
        assert "paybill" not in customer.get(checkout, selection).json()
        for invalid in ("CXMN", "CX#MN", "CXMN##", "12", "00 23"):
            assert owner.post(billing, {**setup, "paybill_account": invalid}).status_code == 200
        assert owner.post(billing, {**setup, "paybill_account": use_paybill}).status_code == 302
        methods = customer.get(checkout, selection).json()
        assert methods["paybill"] == {"paybill": "303030", "account": use_paybill, "amount": "400.00", "currency": "KES"}
        assert methods["method"]["till"] == "123456"
        data.pop("till")
        data.update(paybill="303030", account=use_paybill)
    assert customer.get(checkout, {**selection, "country": "ZA"}).json() == {"method": None}
    member.refresh_from_db()
    assert member.last_activity_at is None

    assert customer.post(checkout, data, content_type="application/json").status_code == 403
    csrf = customer.get("/api/v1/auth/session/").json()["csrf_token"]
    def submit(values):
        return customer.post(checkout, values, content_type="application/json", headers={"X-CSRFToken": csrf})

    assert submit({**data, "amount": "10.00"}).status_code == 409
    if use_paybill:
        assert submit({**data, "account": "00123457"}).status_code == 409
    assert submit(data).json() == {"reference": "RENEWALTILL"}
    assert customer.get(checkout, selection).json()["pending_reference"] == "RENEWALTILL"
    def correct(previous, reference):
        return customer.patch(checkout, {"previous": previous, "reference": reference},
                              content_type="application/json", headers={"X-CSRFToken": csrf})

    assert correct("RENEWALTILL", "initialtill").status_code == 409
    assert correct("RENEWALTILL", "corrected123").json() == {"reference": "CORRECTED123"}
    assert correct("CORRECTED123", "renewaltill").status_code == 200
    assert submit(data).status_code == 200
    assert OfflinePaymentSubmission.objects.count() == 1
    if use_paybill:
        assert OfflinePaymentSubmission.objects.get().paybill_account == use_paybill
    assert not MembershipReceipt.objects.filter(reference="RENEWALTILL").exists()
    pending = customer.get("/api/v1/billing/me/receipts/").json()["pending"]
    assert [(item["reference"], item["amount"]) for item in pending] == [("RENEWALTILL", "400.00")]
    member.refresh_from_db()
    assert member.last_activity_at is not None
    assert owner.get(reverse("admin:finance")).context["rows"][0].confirmed is False

    plan.archived = True
    plan.discount_percent = 0
    plan.save(update_fields=["archived", "discount_percent"])
    # Archived offers cannot accept funds, but an existing claim must remain visible.
    assert customer.get(checkout, selection).json() == {"method": None, "payment_hold": "pending"}
    assert b"Record renewal" in owner.get(reverse("admin:profiles_profile_changelist")).content
    payment = reverse("admin:profile-hold", args=[profile.pk, "record-payment"])
    response = owner.post(payment, {
        "manual-rate": rate.pk, "manual-reference": "RENEWALTILL",
        "manual-amount": "400.00", "manual-paid_at": now.isoformat(),
    }, headers={"Accept": "application/json"})
    assert response.status_code == 200, response.content
    receipt = MembershipReceipt.objects.get(reference="RENEWALTILL")
    assert correct("RENEWALTILL", "toolate123").status_code == 409
    assert customer.get(checkout, selection).json() == {"method": None}
    assert receipt.amount == 400
    assert receipt.subscription.starts_at == term.ends_at
    assert receipt.subscription.ends_at == term.ends_at + timedelta(days=7)
    assert owner.get(reverse("admin:finance")).context["rows"][0].confirmed is True
    assert customer.get("/api/v1/billing/me/receipts/").json()["results"][0]["reference"] == "RENEWALTILL"
    assert customer.get("/api/v1/billing/me/receipts/").json()["pending"] == []
    list_response = owner.get(reverse("admin:subscriptions_subscription_changelist"))
    assert "subscribed_on" in list_response.context["cl"].list_display
    assert b"RENEWALTILL" in list_response.content
    assert b"Last active" in owner.get(reverse("admin:profiles_profile_changelist")).content


@pytest.mark.django_db
def test_daraja_sandbox_verifies_before_extending_and_deduplicates(owner_client, settings, monkeypatch):
    import base64
    from types import ModuleType

    from cryptography.fernet import Fernet

    from apps.subscriptions import daraja
    from apps.subscriptions.models import (
        DarajaSandboxConfiguration,
        DarajaSandboxPayment,
    )
    from apps.subscriptions.tasks import check_daraja_sandbox_payments
    from config.owner_urls import urlpatterns as owner_patterns
    from config.urls import urlpatterns as public_patterns

    urls = ModuleType("daraja_test_urls")
    urls.urlpatterns = [*owner_patterns, *public_patterns]
    settings.ROOT_URLCONF = urls
    settings.PAYMENT_SANDBOX_MODE = True
    settings.DARAJA_SANDBOX_KEY = Fernet.generate_key().decode()
    settings.DARAJA_SANDBOX_CALLBACK_ORIGIN = "https://callback.example.test"
    client, _ = owner_client
    ke, _ = Country.objects.update_or_create(code="KE", defaults={"name": "Kenya", "currency": "KES", "enabled": True})
    region = Region.objects.create(country=ke, name="Sandbox region")
    city = City.objects.create(region=region, name="Sandbox city")
    member = get_user_model().objects.create_user("sandbox-member@example.test")
    Profile.objects.create(owner=member, city=city, display_name="Private sandbox listing")
    plan = MembershipPlan.objects.create(slug="daraja-test", name="Sandbox VIP", published=True)
    rate = MembershipRate.objects.create(plan=plan, country=ke, duration_days=7, amount=500, published=True)
    now = timezone.now()
    existing = Subscription.objects.create(
        owner=member, country=ke, plan=plan, status="active",
        starts_at=now - timedelta(days=2), ends_at=now + timedelta(days=5),
    )
    MembershipReceipt.objects.create(subscription=existing, reference="EXISTING-SBX", amount=500, term_days=7)

    state = {"result": "4999", "merchant": "provider-merchant"}
    def transport(path, headers, payload=None):
        if path.startswith("/oauth/"):
            assert base64.b64decode(headers["Authorization"].split()[1]) == b"test-consumer:mock-secret"
            return {"access_token": "sandbox-test-token"}
        assert headers["Authorization"] == "Bearer sandbox-test-token"
        assert payload["BusinessShortCode"] == "174379"
        assert base64.b64decode(payload["Password"]) == ("174379test-passkey" + payload["Timestamp"]).encode()
        if path.endswith("/processrequest"):
            assert payload["Amount"] == 500 and payload["PhoneNumber"] == "254700000000"
            assert payload["CallBackURL"].startswith("https://callback.example.test/api/v1/billing/daraja/")
            return {"ResponseCode": "0", "CheckoutRequestID": "provider-checkout", "MerchantRequestID": state["merchant"]}
        assert path.endswith("/query") and payload["CheckoutRequestID"] == "provider-checkout"
        return {
            "ResponseCode": "0", "CheckoutRequestID": "provider-checkout",
            "MerchantRequestID": state["merchant"], "ResultCode": state["result"],
        }

    monkeypatch.setattr(daraja, "call_sandbox", transport)
    billing = reverse("admin:billing")
    assert client.post(billing, {
        "action": "connect-daraja", "shortcode": "174379", "consumer_key": "test-consumer",
        "consumer_secret": "mock-secret", "passkey": "test-passkey",
    }).status_code == 302
    assert b"mock-secret" not in bytes(DarajaSandboxConfiguration.objects.get().credentials)
    assert b"mock-secret" not in client.get(billing).content
    assert client.post(billing, {
        "action": "test-daraja", "email": member.email, "rate": rate.pk, "phone": "254700000000",
    }).status_code == 302
    payment = DarajaSandboxPayment.objects.get()
    assert payment.status == "pending"
    callback = reverse("daraja-sandbox-callback", args=[payment.pk])
    provider_webhook = Client(enforce_csrf_checks=True)
    def send_callback():
        return provider_webhook.post(callback, {"Body": {"stkCallback": {
            "CheckoutRequestID": "provider-checkout", "MerchantRequestID": "provider-merchant",
            "ResultCode": 0,
        }}}, content_type="application/json")

    assert send_callback().status_code == 200
    check_daraja_sandbox_payments()
    assert MembershipReceipt.objects.count() == 1
    state.update(result="0", merchant="different-merchant")
    assert send_callback().status_code == 200
    check_daraja_sandbox_payments()
    assert MembershipReceipt.objects.count() == 1
    state["merchant"] = "provider-merchant"
    assert send_callback().status_code == 200
    check_daraja_sandbox_payments()
    payment.refresh_from_db()
    assert payment.status == "confirmed"
    assert payment.receipt.reference == "DARAJA-SBX-provider-checkout"
    assert payment.receipt.subscription.starts_at == existing.ends_at
    assert payment.receipt.subscription.ends_at == existing.ends_at + timedelta(days=7)
    assert send_callback().status_code == 200
    check_daraja_sandbox_payments()
    assert MembershipReceipt.objects.count() == 2
    assert b"View receipt" in client.get(reverse("admin:finance"), {"tab": "stk"}).content
    settings.APP_ENV = "production"
    assert send_callback().status_code == 404


@pytest.mark.django_db
def test_owner_plan_creation_offers_and_reversible_plan_and_rate_trash(owner_client, settings):
    from types import ModuleType

    from config.owner_urls import urlpatterns as owner_patterns
    from config.urls import urlpatterns as public_patterns

    urls = ModuleType("plan_lifecycle_test_urls")
    urls.urlpatterns = [*owner_patterns, *public_patterns]
    settings.ROOT_URLCONF = urls
    owner, _ = owner_client
    ke, _ = Country.objects.update_or_create(code="KE", defaults={
        "name": "Kenya", "currency": "KES", "enabled": True, "listed_in_directory": True,
    })
    city = City.objects.create(region=Region.objects.create(country=ke, name="Plan region"), name="Plan city")
    now = timezone.localtime()
    start, end = now - timedelta(hours=1), now + timedelta(hours=1)
    add = reverse("admin:subscriptions_membershipplan_add")
    form_data = {
        "name": "County Plus", "summary": "A county advertising plan.", "features": "Feature A\nFeature B",
        "audience": "individual", "display_order": 4, "accent": "teal", "featured": "on", "published": "on",
        "discount_percent": 25, "offer_title": "County launch",
        "offer_starts_at_0": start.date().isoformat(), "offer_starts_at_1": start.strftime("%H:%M:%S"),
        "offer_ends_at_0": end.date().isoformat(), "offer_ends_at_1": end.strftime("%H:%M:%S"),
        "rates-TOTAL_FORMS": 1, "rates-INITIAL_FORMS": 0, "rates-MIN_NUM_FORMS": 0, "rates-MAX_NUM_FORMS": 1000,
        "rates-0-country": ke.pk, "rates-0-duration_days": 7, "rates-0-amount": 500, "rates-0-published": "on",
        "_publish": "1",
    }
    invalid_end = {**form_data, "offer_ends_at_0": form_data["offer_starts_at_0"], "offer_ends_at_1": form_data["offer_starts_at_1"]}
    assert b"Set an offer end after its start." in owner.post(add, invalid_end).content
    response = owner.post(add, form_data)
    assert response.status_code == 302, {
        "plan": response.context["adminform"].form.errors if response.status_code == 200 else response.content,
        "rates": response.context["inline_admin_formsets"][0].formset.errors if response.status_code == 200 else None,
    }
    plan = MembershipPlan.objects.get(slug="county-plus")
    rate = plan.rates.get()
    queue = reverse("admin:subscriptions_membershipplan_changelist")
    assert b"Move to trash" in owner.get(queue).content

    member = get_user_model().objects.create_user("plan-check@example.test")
    Profile.objects.create(owner=member, city=city, display_name="Plan test draft")
    customer = Client()
    customer.force_login(member)

    def catalogue():
        return customer.get("/api/v1/pricing/").json()

    [published] = catalogue()
    assert published["accent"] == "teal"
    assert published["features"] == ["Feature A", "Feature B"]
    [quote] = published["rates"]
    assert quote["amount"] == "375.00" and quote["base_amount"] == "500.00"
    assert quote["offer"]["percent"] == 25 and quote["offer"]["title"] == "County launch"
    assert rate.price_at(plan.offer_starts_at - timedelta(seconds=1)) == 500
    assert rate.price_at(plan.offer_ends_at) == 500
    selection = {"selection": {"plan": plan.slug, "country": ke.pk, "days": 7}}
    assert customer.put("/api/v1/auth/onboarding/", selection, content_type="application/json").status_code == 200

    retention = reverse("admin:subscriptions_membershipplan_retention", args=[plan.pk])
    assert owner.get(retention).status_code == 405
    assert owner.post(retention, {"_sheet_delete": "1"}).status_code == 302
    assert catalogue() == []
    assert b"County Plus" in owner.get(queue, {"state": "trash"}).content
    assert owner.post(retention, {"_restore_plan": "1"}).status_code == 302
    assert catalogue()[0]["slug"] == plan.slug

    change = reverse("admin:subscriptions_membershipplan_change", args=[plan.pk])
    edit_data = {**form_data, "rates-INITIAL_FORMS": 1, "rates-0-id": rate.pk, "rates-0-archived": "on"}
    assert owner.post(change, edit_data).status_code == 302
    assert catalogue() == []
    assert customer.get("/api/v1/auth/onboarding/").json()["selected_plan"] is None
    del edit_data["rates-0-archived"]
    assert owner.post(change, edit_data).status_code == 302
    assert catalogue()[0]["rates"][0]["amount"] == "375.00"
    plan.offer_ends_at = now - timedelta(minutes=1)
    plan.save(update_fields=["offer_ends_at"])
    assert catalogue()[0]["rates"][0]["offer"] is None
    assert catalogue()[0]["rates"][0]["amount"] == "500.00"


@pytest.mark.django_db
def test_pricing_quote_before_agency_submission(owner_client):
    admin, _ = owner_client
    now = timezone.now()
    country = Country.objects.create(code="KE", name="Kenya", currency="KES", enabled=True, listed_in_directory=True)
    region = Region.objects.create(country=country, name="Coast")
    city = City.objects.create(region=region, name="Mombasa", listed_in_directory=True)
    plan = MembershipPlan.objects.create(slug="agency-diamond", name="Agency Diamond", audience="organisation", published=True)
    plan.rates.create(country=country, amount=9500, duration_days=30, published=True)
    member = get_user_model().objects.create_user(
        "studio@example.test", adult_policy_acknowledged_at=now, email_verified_at=now,
    )
    draft = ListingOnboarding.objects.create(
        owner=member, kind="organisation", country=country, agency_city=city,
        agency_contact_phone="+254712345678", agency_name="Private studio", step=5,
    )
    client = Client()
    client.force_login(member)
    endpoint = "/api/v1/auth/onboarding/"
    selection = {"plan": plan.slug, "country": "KE", "days": 30}

    def put(**body):
        return client.put(endpoint, body, content_type="application/json")

    with override_settings(ROOT_URLCONF="config.urls"):
        action = {"action": "request", "requested_limit": 16}
        for size in (10, 11.5, 32768):
            assert put(selection=selection, capacity_action={**action, "requested_limit": size}).status_code == 400
        assert put(capacity_action=action).status_code == 400
        assert put(capacity_action=action, selection=selection, submit_agency=True).status_code == 400
        assert put(capacity_action={"action": "quote"}, selection=selection).status_code == 400
        assert not AgencyCapacityRequest.objects.exists()
        first = put(selection=selection, capacity_action=action).json()
        assert first["step"] == 5 and not first["agency_consent"] and not first["agency_listing"]
        assert first["capacity"]["requested_limit"] == 16
        assert first["capacity"]["status"] == "requested"
        pk = first["capacity"]["id"]
        assert put(selection=selection, capacity_action=action).json()["capacity"]["id"] == pk
        assert put(selection=selection, capacity_action={**action, "requested_limit": 17}).status_code == 400
        assert put(capacity_action={"action": "close", "request_id": pk}).json()["capacity"]["status"] == "closed"
        pk = put(selection=selection, capacity_action=action).json()["capacity"]["id"]
        other = Client()
        other.force_login(get_user_model().objects.create_user("other-studio@example.test"))
        assert other.get(endpoint).json()["capacity"] is None
        assert other.put(endpoint, {"capacity_action": {"action": "close", "request_id": pk}},
                         content_type="application/json").status_code == 400
        assert not MassageAgency.objects.exists()

    queue = reverse("admin:locations_massageagency_changelist")
    page = admin.get(queue)
    assert b"Private studio" in page.content and b"16 total places" in page.content
    send = reverse("admin:locations_massageagency_draft_quote", args=[draft.pk])
    assert admin.get(send).status_code == 405
    assert client.post(send, {"request_id": pk, "action": "quote", "amount": 1200}).status_code != 200
    assert admin.post(send, {"request_id": pk, "action": "quote", "amount": 0}).status_code == 302
    assert AgencyCapacityRequest.objects.get(pk=pk).status == "requested"
    assert admin.post(send, {"request_id": pk, "action": "quote", "amount": 1200}).status_code == 302
    assert not MassageAgency.objects.exists()

    workspace = "/api/v1/agency-workspace/"
    with override_settings(ROOT_URLCONF="config.urls"):
        quote = client.get(endpoint).json()["capacity"]
        assert quote["status"] == "quoted" and quote["quoted_amount"] == "1200.00"
        assert quote["currency"] == "KES" and quote["term_end"] is None
        assert put(step=4, selection=selection).json()["capacity"] == quote
        assert put(submit_agency=True).status_code == 400
        assert not MassageAgency.objects.exists()
        result = put(submit_agency=True, agency_consent=True)
        assert result.json()["capacity"] == quote
        agency = MassageAgency.objects.get(owner=member)
        assert not agency.approved and not draft.capacity_requests.filter(pk=pk).exists()
        assert client.get(workspace).json()["agency"]["capacity"] == quote
        assert client.post(workspace, {"action": "accept", "request_id": pk},
                           content_type="application/json").status_code == 200

    assert b"Roster quotes before publication" not in admin.get(queue).content
    manage = reverse("admin:locations_massageagency_manage", args=[agency.pk])
    payment = {"request_id": pk, "action": "confirm", "amount": 1200, "currency": "KES", "reference": "TESTQUOTE"}
    admin.post(manage, payment)
    assert AgencyCapacityRequest.objects.get(pk=pk).status == "accepted" and roster_limit(agency) == 10
    term = Subscription.objects.create(owner=member, country=country, plan=plan, status="active",
                                       starts_at=now, ends_at=now + timedelta(days=30))
    admin.post(manage, payment)
    assert AgencyCapacityRequest.objects.get(pk=pk).term == term
    assert roster_limit(agency) == 16 and not MassageAgency.published().exists()


@pytest.mark.django_db
def test_agency_checkout_and_direct_roster(owner_client):
    admin, _ = owner_client
    now = timezone.now()
    user = get_user_model().objects.create_user(
        "direct@example.test", email_verified_at=now, adult_policy_acknowledged_at=now,
    )
    country = Country.objects.create(code="KE", name="Kenya", currency="KES", enabled=True, listed_in_directory=True)
    region = Region.objects.create(country=country, name="Coast")
    city = City.objects.create(region=region, name="Mombasa", listed_in_directory=True)
    plan = MembershipPlan.objects.create(slug="agency-diamond", name="Agency Diamond", audience="organisation", published=True)
    rate = plan.rates.create(country=country, amount=9500, duration_days=30, published=True)
    agency = MassageAgency.objects.create(owner=user, city=city, name="Studio", publication_consent=True, approved=True)
    ListingOnboarding.objects.create(
        owner=user, kind="organisation", agency_name=agency.name, agency_city=city, rate=rate,
        country=country, agency_contact_phone="+254712345678", agency_consent=True,
    )
    client = Client()
    client.force_login(user)
    workspace = "/api/v1/agency-workspace/"
    checkout = "/api/v1/billing/me/mpesa-till/"
    public = f"/api/v1/massage-agencies/{agency.pk}/"
    selection = {"plan": plan.slug, "country": "KE", "days": 30}
    manage = reverse("admin:locations_massageagency_manage", args=[agency.pk])
    queue = reverse("admin:locations_massageagency_changelist")

    def send(action, **fields):
        return client.post(workspace, {"action": action, **fields}, content_type="application/json")

    with override_settings(ROOT_URLCONF="config.urls"):
        assert client.get(checkout, selection).json() == {"method": None}
        assert send("instructions").json()["agency"]["instructions_requested"]
        assert send("default_contact", contact_source="personal").status_code == 400
        details = {"display_name": "Member A", "contact_source": "personal", "contact_phone": "0712000000"}
        assert send("add", **details).status_code == 400
        assert send("add", **{**details, "contact_phone": "wrong"}, permission=True).status_code == 400
        assert send("add", **details, permission=True).status_code == 400
        details = {"display_name": "Member A", "contact_source": "agency"}
        assert send("add", **details, permission=True).status_code == 200
        assert send("add", **details, permission=True).status_code == 400
        result = send("add", display_name="Member B", contact_source="agency", contact_phone="fake", permission=True)
        assert result.status_code == 200
        a, b = result.json()["agency"]["entries"]
        assert a["contact_phone"] == "+254712345678" and b["contact_phone"] == "+254712345678"
        assert a["status"] == b["status"] == "review"
        assert not Profile.objects.filter(owner=user).exists()
    billing = reverse("admin:billing")
    assert admin.post(billing, {"mpesa_enabled": "on", "mpesa_till": "123456"}).status_code == 302
    bank = {"action": "save-paybill", "paybill_number": "123450", "paybill_account": "00123456"}
    assert admin.post(billing, {**bank, "paybill_enabled": "on"}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        assert client.get(checkout, selection).json()["paybill"]["amount"] == "9500.00"
    assert admin.post(billing, bank).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        assert "paybill" not in client.get(checkout, selection).json()
        assert client.get(checkout, selection).json()["method"]["amount"] == "9500.00"
        assert client.get(checkout, {**selection, "days": 7}).json() == {"method": None}
        payment = {**selection, "reference": "AGENCYTEST", "till": "123456", "amount": "9500.00"}
        assert client.post(checkout, {**payment, "amount": "1.00"}, content_type="application/json").status_code == 409
        assert client.post(checkout, payment, content_type="application/json").status_code == 200
        assert client.get(checkout, selection).json()["pending_reference"] == "AGENCYTEST"
        assert client.get(public).status_code == 404
        other = Client()
        other.force_login(get_user_model().objects.create_user("outside@example.test"))
        assert other.get(checkout, selection).json() == {"method": None}
        assert other.post(workspace, {"action": "remove", "entry_id": a["id"]}, content_type="application/json").status_code == 400
        assert not other.get(workspace).json()["agency"]
    content = admin.get(queue).content
    assert b"AGENCYTEST" in content and b"Member A" in content and b"Payment instructions requested" in content
    assert admin.post(manage, {"action": "membership", "rate": rate.pk, "amount": "9500.00",
                               "reference": "AGENCYTEST", "paid_at": now.strftime("%Y-%m-%dT%H:%M")}).status_code == 302
    assert MembershipReceipt.objects.filter(reference="AGENCYTEST").exists()
    with override_settings(ROOT_URLCONF="config.urls"):
        assert client.get(public).json()["managed_roster"] == []
        assert "pending_reference" not in client.get(checkout, selection).json()
    review = {"action": "review_roster", "adult": "on", "identity": "on", "approve": "on", "revision": 1}
    admin.post(manage, {**review, "entry_id": a["id"]})
    assert not agency.roster.filter(status="active").exists()
    for row in [a, b]:
        assert admin.post(manage, {**review, "entry_id": row["id"], "consent": "on"}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        published = client.get(public).json()
        assert published["roster_count"] == 2
        assert all("contact_phone" not in row and "contact_source" not in row for row in published["managed_roster"])
        assert send("edit", **details, permission=True, revision=1, entry_id=a["id"]).status_code == 400
        assert send("edit", **details, permission=True, introduction="Revised", revision=2, entry_id=a["id"]).status_code == 200
        assert client.get(public).json()["roster_count"] == 1
        assert client.put("/api/v1/auth/onboarding/", {"agency_contact_phone": "0712000111"},
                          content_type="application/json").status_code == 200
        assert client.get(public).json()["managed_roster"] == []
        assert send("remove", entry_id=a["id"]).status_code == 200
        assert len(client.get(workspace).json()["agency"]["entries"]) == 1

@pytest.mark.django_db
def test_agency_member_profile_and_media(owner_client, monkeypatch, settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = str(tmp_path)
    from django.core.files.uploadedfile import SimpleUploadedFile

    admin, _ = owner_client
    now = timezone.now()
    user = get_user_model().objects.create_user(
        "studio@example.test", date_joined=now-timedelta(days=800), email_verified_at=now, adult_policy_acknowledged_at=now,
    )
    country = Country.objects.create(code="KE", name="Kenya", currency="KES", enabled=True, listed_in_directory=True)
    region = Region.objects.create(country=country, name="Coast")
    city = City.objects.create(region=region, name="Mombasa", listed_in_directory=True)
    plan = MembershipPlan.objects.create(slug="agency-diamond", name="Agency Diamond", audience="organisation", published=True)
    agency = MassageAgency.objects.create(owner=user, city=city, name="Studio", publication_consent=True, approved=True)
    term = Subscription.objects.create(owner=user, country=country, plan=plan, status="active",
                                       starts_at=now, ends_at=now + timedelta(days=30))
    ListingOnboarding.objects.create(owner=user, kind="organisation", agency_name=agency.name,
                                     agency_city=city, country=country, agency_contact_phone="+254712345678")
    service = ListingService.objects.create(name="Catalogue service", active=True)
    private = ListingService.objects.create(name="Private service")
    client, other = Client(), Client()
    client.force_login(user)
    other.force_login(get_user_model().objects.create_user("other@example.test"))
    workspace = "/api/v1/agency-workspace/"
    public = f"/api/v1/massage-agencies/{agency.pk}/"
    manage = reverse("admin:locations_massageagency_manage", args=[agency.pk])
    queue = reverse("admin:locations_massageagency_changelist")
    monkeypatch.setattr("apps.profiles.photos.clean_photo", lambda data, square: b"cleaned")
    monkeypatch.setattr("apps.profiles.videos.validate_video", lambda data: b"encoded")
    data = {"action": "add", "display_name": "Member", "permission": True,
            "contact_source": "agency", "services": [str(service.pk)],
            "details": {"declared_age": 27, "languages": ["English"], "meeting_preferences": ["incall"]}}

    media_settings = reverse("admin:settings-section", args=["media"])
    assert admin.post(media_settings, {"individual_photos": "on", "individual_videos": "on"}).status_code == 302

    def photo(consent=True):
        return {"photo": SimpleUploadedFile("private.jpg", b"raw"), "kind": "main", "consent": consent}

    def video():
        return {"title": "Private clip", "video": SimpleUploadedFile("clip.mp4", b"raw"), "consent": True}

    with override_settings(ROOT_URLCONF="config.urls"):
        for invalid in [{"details": {"declared_age": 17}}, {"services": [str(private.pk)]}]:
            assert client.post(workspace, {**data, **invalid}, content_type="application/json").status_code == 400
        member = client.post(workspace, data, content_type="application/json").json()["agency"]["entries"][0]
        assert member["details"]["languages"] == ["English"] and member["services"] == data["services"]
        base = f"{workspace}{member['id']}/"
        photos, videos = base + "photos/", base + "videos/"
        assert other.get(photos).status_code == other.post(photos, photo()).status_code == 404
        assert not client.get(workspace).json()["agency"]["photo_uploads_enabled"]
        assert client.post(photos, photo()).status_code == 403
    assert admin.post(media_settings, {"agency_photos": "on", "agency_videos": "on"}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        assert client.post(photos, photo(False)).status_code == 400
        main = client.post(photos, photo()).json()
        assert main["status"] == "pending"
        assert client.post(photos, photo()).status_code == 400
        assert client.post(videos, video()).status_code == 403
        owner_file = photos + main["id"] + "/"
        assert other.get(owner_file).status_code == other.delete(owner_file).status_code == 404
        assert client.get(owner_file).content == b"cleaned"
        image = "/api/v1/agency-media/" + main["id"] + "/"
        assert Client().get(image).status_code == 404
    preview = reverse("admin:locations_massageagency_media", args=[main["id"]])
    assert admin.get(preview).content == b"cleaned"
    assert preview.encode() in admin.get(queue).content
    review = {"entry_id": member["id"], "revision": 1, "action": "review_media",
              "media_id": main["id"], "previous": "pending", "decision": "approved"}
    admin.post(manage, review)
    member_review = {"action": "review_roster", "entry_id": member["id"], "revision": 1,
                     "adult": "on", "identity": "on", "approve": "on", "consent": "on"}
    assert admin.post(manage, member_review).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        assert Client().get(image).status_code == 404
    assert admin.post(media_settings, {"agency_photos": "on"}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        flags = client.get(workspace).json()["agency"]
        assert flags["photo_uploads_enabled"] and not flags["video_uploads_enabled"]
        assert flags["entries"][0]["main_photo"] == main["id"]
        assert flags["entries"][0]["media_pending"] == 1
        assert client.post(videos, video()).status_code == 403
    assert admin.post(media_settings, {"agency_videos": "on"}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        assert client.get(owner_file).content == b"cleaned"
        assert client.post(photos, {**photo(), "kind": "portfolio"}).status_code == 403
        clip = client.post(videos, video()).json()
        movie = "/api/v1/agency-media/" + clip["id"] + "/"
        assert Client().get(movie).status_code == 404
    review["revision"] = 2
    for media in [main, clip]:
        assert admin.post(manage, {**review, "media_id": media["id"]}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        row = Client().get(public).json()["managed_roster"][0]
        assert row["main_photo"] == main["id"] and row["videos"] == [clip["id"]]
        report_url = public + "report/"
        guest = Client(enforce_csrf_checks=True)
        payload = {"reason": "withdraw", "person_id": row["id"], "media_id": clip["id"]}
        assert guest.post(report_url, payload).status_code == 403
        token = guest.get("/api/v1/auth/session/").json()["csrf_token"]
        headers = {"HTTP_X_CSRFTOKEN": token, "content_type": "application/json"}
        assert guest.post(report_url, {**payload, "person_id": row["id"] + 1}, **headers).status_code == 400
        assert guest.post(report_url, {"reason": "withdraw", "media_id": clip["id"]}, **headers).status_code == 404
        assert guest.post(report_url, payload, **headers).status_code == 201
        media_case = ContentReport.objects.get(media_id=clip["id"])
        assert media_case.agency == agency and media_case.person_id == row["id"] and not media_case.held
        assert guest.post(report_url, {"reason": "removal", "person_id": row["id"]}, **headers).status_code == 201
        person_case = ContentReport.objects.get(scope="person")
        assert guest.post(report_url, {"reason": "exploitation"}, **headers).status_code == 201
        agency_case = ContentReport.objects.get(scope="agency")
    for case, check in ((media_case, "media"), (person_case, "person"), (agency_case, "agency")):
        url = reverse("admin:profiles_contentreport_change", args=[case.pk])
        assert admin.get(url).status_code == 200
        decision = {"revision": 0, "decision": "reviewing", "action": "hold"}
        assert admin.post(url, decision).status_code == 400
        assert admin.post(url, {**decision, "note": "Review requested"}).status_code == 302
        with override_settings(ROOT_URLCONF="config.urls"):
            assert Client().get(movie).status_code == 404
            assert Client().get(image).status_code == (200 if check == "media" else 404)
            if check == "agency":
                assert Client().get(public).status_code == 404
            else:
                visible = Client().get(public).json()["managed_roster"]
                assert (visible == []) if check == "person" else (visible[0]["videos"] == [])
        revision = case.decisions.first().pk
        assert admin.post(url, {"revision": revision, "decision": "dismissed", "note": "No issue"}).status_code == 400
        assert admin.post(url, {"revision": revision, "decision": "dismissed", "action": "release",
                                "note": "Reviewed evidence"}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        card = Client().get("/api/v1/massage-agencies/featured/").json()[0]
        assert card["managed_roster"][0]["main_photo"] == main["id"]
        assert "videos" not in card["managed_roster"][0]
        assert "Private clip" not in str(row) and "declared_age" not in str(row) and row["age"] is None
        assert row["services"] == [service.name]
        service.active = False
        service.save()
        assert Client().get(public).json()["managed_roster"][0]["services"] == []
        assert "no-store" in Client().get(image)["Cache-Control"]
        response = Client().get(movie, HTTP_RANGE="bytes=0-2")
        assert response.status_code == 206 and response.content == b"enc"
        replacement = client.post(videos, {**video(), "replaces": clip["id"]}).json()
        replacement_url = "/api/v1/agency-media/" + replacement["id"] + "/"
        assert Client().get(replacement_url).status_code == 404
        assert Client().get(movie).status_code == 200
    assert admin.post(manage, {**review, "media_id": replacement["id"]}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        assert Client().get(movie).status_code == 404
        movie = replacement_url
        assert Client().get(movie).status_code == 200
        term.ends_at = now
        term.starts_at = now - timedelta(days=30)
        term.save()
        assert Client().get(image).status_code == Client().get(movie).status_code == 404
        term.ends_at = now + timedelta(days=1)
        term.save()
    assert admin.post(manage, {**review, "previous": "approved", "decision": "rejected"}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        assert Client().get(image).status_code == client.get(owner_file).status_code == 404
        assert client.delete(owner_file).status_code == 204
        assert Client().get(movie).status_code == 200
        edit = {**data, "action": "edit", "entry_id": member["id"], "revision": 2, "services": [], "display_name": "New"}
        assert client.post(workspace, edit, content_type="application/json").status_code == 200
        assert Client().get(movie).status_code == 404
        assert client.get(videos).json()[0]["status"] == "pending"

@pytest.mark.django_db
def test_media_settings_separate_audiences_and_default_closed(owner_client, settings):
    admin, _ = owner_client
    url = reverse("admin:settings-section", args=["media"])
    assert Client().get(url).status_code == 302
    assert Client().post(url, {"agency_videos": "on"}).status_code == 302
    settings.APP_ENV = "production"
    settings.DEBUG = False
    assert not any(PlatformSettings.upload_policy().values())
    assert not any(PlatformSettings.upload_policy(agency=True).values())
    PlatformSettings.objects.update_or_create(pk=1, defaults={"brand_name": "Test studio"})
    assert b"Save upload settings" in admin.get(url).content
    for enabled in ["individual_photos", "individual_videos", "agency_photos", "agency_videos"]:
        assert admin.post(url, {enabled: "on"}).status_code == 302
        record = PlatformSettings.objects.get(pk=1)
        assert record.brand_name == "Test studio"
        for audience in ["individual", "agency"]:
            policy = PlatformSettings.upload_policy(agency=audience == "agency")
            assert policy["photo_uploads_enabled"] == (enabled == audience + "_photos")
            assert policy["video_uploads_enabled"] == (enabled == audience + "_videos")
    assert admin.post(url, {}).status_code == 302
    assert not any(PlatformSettings.upload_policy(agency=True).values())

@pytest.mark.django_db
@pytest.mark.parametrize("agency", [True, False])
def test_finance_offline_reconciliation(owner_client, agency, monkeypatch):
    from io import BytesIO
    from unittest.mock import Mock

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    from apps.subscriptions import daraja
    from apps.subscriptions.models import OfflinePaymentSubmission

    admin, _ = owner_client
    url = reverse("admin:finance")
    assert Client().get(url).status_code == 302
    assert b"Finance centre" in admin.get(url).content
    assert admin.post(url, {"action": "save", "offline_enabled": "on"}).status_code == 200
    now = timezone.now()
    country = Country.objects.create(code="KE", name="Kenya", currency="KES", enabled=True, listed_in_directory=True)
    city = City.objects.create(region=Region.objects.create(country=country, name="Coast"),
                               name="Mombasa", listed_in_directory=True)
    audience = "organisation" if agency else "individual"
    plan = MembershipPlan.objects.create(name="Membership", slug="agency-diamond" if agency else "regular",
                                         audience=audience, published=True)
    plan.rates.create(country=country, amount=9500, duration_days=30, published=True)
    user = get_user_model().objects.create_user("finance@example.test", email_verified_at=now, adult_policy_acknowledged_at=now)
    if agency:
        MassageAgency.objects.create(name="Studio", city=city, owner=user)
        ListingOnboarding.objects.create(owner=user, kind="organisation", agency_city=city, step=5)
    else:
        Profile.objects.create(owner=user, city=city, display_name="Member")
    client = Client()
    client.force_login(user)
    icon = BytesIO()
    Image.new("RGB", (30, 30)).save(icon, "PNG")
    setup = {"action": "save", "offline_enabled": "on", "offline_instructions": "Local test desk"}
    assert admin.post(url, {**setup, "logo_method": "offline",
                      "logo": SimpleUploadedFile("icon.png", icon.getvalue())}).status_code == 302
    selection = {"plan": plan.slug, "days": 30, "country": "KE"}
    api = "/api/v1/billing/me/mpesa-till/"
    with override_settings(ROOT_URLCONF="config.urls"):
        methods = client.get(api, selection).json()
        assert methods["icons"]["offline"].startswith("data:image/png;base64,")
        payload = {**selection, **methods["offline"], "reference": "OFFTEST123"}
        def send(**changes):
            return client.post(api, {**payload, **changes}, content_type="application/json")
        assert send(offline="Other").status_code == 409
        assert send(amount="1").status_code == 409
        assert send().status_code == 200
        assert send(reference="OTHER1234").status_code == 409
        assert client.get(api, {**selection, "days": 7}).json()["payment_hold"] == "pending"
        assert client.post("/api/v1/billing/me/stk/", {**selection, "amount": "9500", "phone": "254712000000"},
                           content_type="application/json").status_code == 400
    assert not Subscription.objects.filter(owner=user).exists()
    item = OfflinePaymentSubmission.objects.get(owner=user)
    listing = user.massageagency if agency else user.profile
    target = reverse("admin:locations_massageagency_change" if agency else "admin:profiles_profile_change",
                     args=[listing.pk])
    table = admin.get(url, {"q": "Studio" if agency else "Member"}).content
    assert b"OFFTEST123" in table and target.encode() in table and b"<table" in table
    header = table.split(b"<thead>")[1].split(b"</thead>")[0]
    for menu in (b"types", b"plans", b"methods", b"dates", b"amounts", b"statuses", b"listing-search"):
        assert b'popovertarget="' + menu + b'"' in header
        assert b'popover id="' + menu + b'"' in table
    assert b"Apply filters" not in table
    search = b"Studio" if agency else b"Member"
    assert b'?q=' + search + b'&amp;channel=offline"' in table
    filtered = admin.get(url, {"q": search.decode(), "channel": "offline", "state": "pending", "page": 1}).content
    assert b"OFFTEST123" in filtered
    assert b'?q=' + search + b'&amp;channel=offline&amp;state=rejected"' in filtered
    assert b"OFFTEST123" not in admin.get(url, {"channel": "offline", "state": "rejected"}).content
    for method in ("paybill", "daraja", "till", "offline", "icons", "paypal"):
        page = admin.get(reverse("admin:billing"), {"method": method})
        assert page.status_code == 200 and b"PayPal" not in page.content
    assert b"PayPal" not in table
    methods_url = reverse("admin:billing")
    assert admin.post(methods_url + "?method=offline", {"action": "options",
        "offline_enabled": "on", "offline_instructions": "Local test desk",
    }).status_code == 302
    assert admin.post(methods_url + "?method=icons", {
        "action": "options", "logo_method": "offline", "reset": "on",
    }).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        updated = client.get(api, selection).json()
        assert "offline" in updated and "icons" not in updated
    assert admin.post(url, {"action": "reject", "payment": item.pk, "reference": item.reference,
                            "reason": "Check the reference"}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        assert client.get(api, selection).json()["rejection"] == "Check the reference"
        assert send(reference="FIXED1234").status_code == 200
    item = OfflinePaymentSubmission.objects.get(reference="FIXED1234")
    decision = {"action": "confirm", "reference": item.reference, "payment": item.pk,
                "amount": "9500.00", "paid_at": now.isoformat(), "matched": "on"}
    admin.post(url, {**decision, "amount": "1"})
    assert not Subscription.objects.filter(owner=user).exists()
    assert admin.post(url, decision).status_code == 302
    receipt = MembershipReceipt.objects.get(reference=item.reference)
    assert receipt.subscription.owner == user and receipt.subscription.plan == plan
    with override_settings(ROOT_URLCONF="config.urls"):
        if agency:
            listing = client.get("/api/v1/auth/onboarding/").json()["agency_listing"]
            assert listing["membership_end"] == receipt.subscription.ends_at.isoformat()
            assert listing["limit"] == 10 and listing["used"] == 0
        png = client.get(f"/api/v1/billing/me/receipts/{receipt.pk}/png/")
        assert png["Content-Type"] == "image/png" and b"".join(png.streaming_content).startswith(b"\x89PNG")
    assert admin.post(url, decision).status_code == 404
    assert Subscription.objects.filter(owner=user).count() == 1
    assert item.reference.encode() in admin.get(url, {"state": "confirmed"}).content
    for resource, record in (("membershipreceipt", receipt), ("subscription", receipt.subscription)):
        index = reverse(f"admin:subscriptions_{resource}_changelist")
        detail = reverse(f"admin:subscriptions_{resource}_change", args=[record.pk])
        page = admin.get(index, {"q": "Studio" if agency else "Member", "o": "-0"})
        assert target.encode() in page.content and detail.encode() in page.content
        for menu in ("types", "plans", "amounts", "statuses", "listing-search"):
            assert f'popovertarget="{menu}"'.encode() in page.content
        assert b'class="transactions-table"' in page.content
        assert b'aria-current="page"' in page.content
        assert b'<h2>Finance</h2>' in page.content
        assert item.reference.encode() in page.content
        day = timezone.localdate().isoformat()
        is_receipt = resource == "membershipreceipt"
        key = "paid" if is_receipt else "joined"
        filters = {"tier": plan.slug, "audience": audience, key + "_from": day, key + "_to": day,
                   "state": "paid" if is_receipt else "active", "o": "-3" if is_receipt else "-8"}
        assert list(admin.get(index, filters).context["cl"].result_list) == [record]
        for invalid in ({"tier": "unknown"}, {"audience": "individual" if agency else "organisation"},
                        {key + "_from": "2100-01-01", key + "_to": ""}):
            assert not admin.get(index, {**filters, **invalid}).context["cl"].result_list
        if not is_receipt:
            assert not admin.get(index, {"ends_to": "2000-01-01"}).context["cl"].result_list
            assert not admin.get(index, {"starts_from": "2100-01-01"}).context["cl"].result_list
        record_page = admin.get(detail)
        assert target.encode() in record_page.content
        assert b"Finance centre" in record_page.content
        assert admin.get(target).status_code == 200
        assert b"Finance centre" in page.content
    assert admin.get(reverse("admin:subscriptions_membershipreceipt_changelist"),
                     {"state": "paid"}).context["totals"][0]["net"] == 9500
    assert admin.post(url, {"action": "save"}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        methods = client.get(api, selection).json()
        assert methods["confirmed_reference"] == item.reference and "offline" not in methods
        assert send(reference="ANOTHER123").status_code == 400

    sandbox = Mock()
    sandbox.push.return_value = {"ResponseCode": "0", "CheckoutRequestID": "test01", "MerchantRequestID": "merchant"}
    sandbox.query.return_value = {**sandbox.push.return_value, "ResultCode": "0"}
    for module in ("daraja", "finance"):
        monkeypatch.setattr(f"apps.subscriptions.{module}.configured_sandbox", lambda: sandbox)
        monkeypatch.setattr(f"apps.subscriptions.{module}.callback_origin", lambda: "https://example.test")
    with override_settings(PAYMENT_SANDBOX_MODE=True):
        assert admin.post(url, {**setup, "stk_enabled": "on"}).status_code == 302
        with override_settings(ROOT_URLCONF="config.urls"):
            assert client.get(api, selection).json()["stk"]["amount"] == "9500.00"
            push = {**selection, "amount": "9500", "phone": "254712000000"}
            response = client.post("/api/v1/billing/me/stk/", push, content_type="application/json")
            assert response.json()["status"] == "pending"
            assert send(reference="ANOTHER123").status_code == 409
            attempt = daraja.DarajaSandboxPayment.objects.get(owner=user)
            daraja.reconcile_payment(attempt, sandbox)
            daraja.reconcile_payment(attempt, sandbox)
            assert client.get(api, selection).json()["stk_status"] == "confirmed"
            assert MembershipReceipt.objects.filter(subscription__owner=user).count() == 2

            inbox = "/api/v1/notifications/"
            notices = client.get(inbox).json()
            assert notices["unread"] == 3
            notice = notices["results"][0]
            assert notice["kind"] == "payment" and "Sandbox" in notice["title"]
            assert client.post(f"{inbox}payment/{notice['id']}/read/").status_code == 204
            assert client.get(inbox).json()["unread"] == 2
            other = Client()
            other.force_login(get_user_model().objects.create_user("other@example.test", email_verified_at=now,
                                                                   adult_policy_acknowledged_at=now))
            assert other.get(inbox).json()["unread"] == 0
            assert other.post(f"{inbox}payment/{notice['id']}/read/").status_code == 404

            from apps.subscriptions.tasks import check_daraja_sandbox_payments

            sandbox.push.return_value["CheckoutRequestID"] = "cancel"
            assert client.post("/api/v1/billing/me/stk/", push, content_type="application/json").status_code == 200
            sandbox.query.return_value = {**sandbox.push.return_value, "ResultCode": "1032"}
            daraja.DarajaSandboxPayment.objects.filter(checkout_id="cancel").update(next_check_at=now)
            check_daraja_sandbox_payments()
            check_daraja_sandbox_payments()
            assert client.get(api, selection).json()["stk_status"] == "failed"
            assert client.get(inbox).json()["unread"] == 3
            sandbox.push.return_value["CheckoutRequestID"] = "delayed"
            assert client.post("/api/v1/billing/me/stk/", push, content_type="application/json").status_code == 200
            delayed = daraja.DarajaSandboxPayment.objects.filter(checkout_id="delayed")
            delayed.update(created_at=now - daraja.ATTEMPT_LIFETIME)
            check_daraja_sandbox_payments()
            assert delayed.get().status == "review"
            assert client.get(inbox).json()["unread"] == 4
            assert MembershipReceipt.objects.filter(subscription__owner=user).count() == 2
        sandbox.query.return_value = {**sandbox.push.return_value, "ResultCode": "0"}
        # Temporarily unavailable listing must not lose a successful debit.
        get_user_model().objects.filter(pk=user.pk).update(is_active=False)
        assert admin.post(url, {"action": "recheck", "attempt": delayed.get().pk}).status_code == 302
        assert delayed.get().status == "review" and delayed.get().provider_confirmed_at
        assert b"Retry activation" in admin.get(url, {"tab": "stk"}).content
        assert admin.post(url, {"action": "no-debit", "matched": "on", "attempt": delayed.get().pk}).status_code == 302
        assert delayed.get().status == "review" and not delayed.get().closed_by_id
        get_user_model().objects.filter(pk=user.pk).update(is_active=True)
        with override_settings(ROOT_URLCONF="config.urls"):
            client.force_login(user)
            assert client.get(api, selection).json()["payment_hold"] == "activation"
            prompts = client.get("/api/v1/billing/me/receipts/").json()["prompts"]
            assert len(prompts) == 1 and prompts[0]["stage"] == "activation"
            assert "checkout_id" not in prompts[0] and "merchant_request_id" not in prompts[0]
            assert client.post("/api/v1/billing/me/stk/", push, content_type="application/json").status_code == 400
        checks = sandbox.query.call_count
        with override_settings(PAYMENT_SANDBOX_MODE=False):
            assert admin.post(url, {"action": "recheck", "attempt": delayed.get().pk}).status_code == 302
        assert sandbox.query.call_count == checks
        with override_settings(ROOT_URLCONF="config.urls"):
            assert client.get("/api/v1/billing/me/receipts/").json()["prompts"] == []
        assert delayed.get().status == "confirmed"
        assert target.encode() in admin.get(url, {"tab": "stk", "q": "delayed"}).content
        assert MembershipReceipt.objects.filter(subscription__owner=user).count() == 3

    # Exercise the production adapter entirely in memory. Do not issue network requests.
    from apps.subscriptions import finance

    monkeypatch.undo()
    user.email = "member@example.org"
    user.save(update_fields=["email"])
    config = dict(shortcode="123456", consumer_key="fixture", consumer_secret="fixture", passkey="fixture")
    def transport(origin, path, headers, payload=None):
        assert origin == "https://api.safaricom.co.ke"
        if path.startswith("/oauth/"):
            return {"access_token": "fixture"}
        if path.endswith("/processrequest"):
            assert payload["Amount"] == 9500 and payload["PartyB"] == "123456"
            assert "/daraja/live/callback/" in payload["CallBackURL"]
            return {"ResponseCode": "0", "MerchantRequestID": "merchant", "CheckoutRequestID": "live-fixture"}
        assert path.endswith("/query") and payload["CheckoutRequestID"] == "live-fixture"
        return {"ResponseCode": "0", "MerchantRequestID": "merchant", "CheckoutRequestID": "live-fixture",
                "ResultCode": "0"}

    monkeypatch.setattr(daraja, "_call", transport)
    with override_settings(APP_ENV="production", PAYMENT_SANDBOX_MODE=False, DARAJA_LIVE_ENABLED=True,
                           DARAJA_LIVE=config, DARAJA_LIVE_CALLBACK_ORIGIN="https://example.org"):
        assert finance.live_enabled()
        assert admin.post(url, {"action": "save", "live_stk_enabled": "on"}).status_code == 302
        with override_settings(ROOT_URLCONF="config.urls"):
            client.force_login(user)
            assert client.get(api, selection).json()["sandbox"] is False
            assert client.post("/api/v1/billing/me/stk/", push, content_type="application/json").status_code == 200
            live = daraja.DarajaSandboxPayment.objects.get(is_sandbox=False)
            hook = reverse("daraja-live-callback", args=[live.pk])
            event = {"Body": {"stkCallback": {"CheckoutRequestID": "live-fixture", "MerchantRequestID": "merchant"}}}
            assert Client().post(hook, event, content_type="application/json").status_code == 200
            assert not MembershipReceipt.objects.filter(reference="DARAJA-live-fixture").exists()
            check_daraja_sandbox_payments()
            check_daraja_sandbox_payments()
            assert MembershipReceipt.objects.filter(reference="DARAJA-live-fixture").count() == 1
            assert client.get(inbox).json()["results"][0]["title"] == "Payment confirmed"


@pytest.mark.django_db
def test_finance_receipt_filters_and_totals(owner_client):
    client, owner = owner_client
    now = timezone.now()
    country = Country.objects.create(code="KE", name="Kenya", currency="KES")
    profile = Profile.objects.create(owner=owner, display_name="Local member")
    for index in range(27):
        term = Subscription.objects.create(owner=owner, country=country, starts_at=now,
                                           ends_at=now + timedelta(days=7), status="active")
        refund = {0: 100, 1: 25}.get(index, 0)
        MembershipReceipt.objects.create(
            subscription=term, amount=100, term_days=7, paid_at=now,
            reference="DARAJA-SBX-TEST" if index == 2 else f"TEST-{index:02}",
            refunded_amount=refund, refunded_at=now if refund else None,
        )
    url = reverse("admin:subscriptions_membershipreceipt_changelist")
    result = client.get(url, {"p": 2, "o": "0"})
    assert len(result.context["cl"].result_list) == 2
    assert reverse("admin:profiles_profile_change", args=[profile.pk]).encode() in result.content
    assert result.context["totals"] == [{"currency": "KES", "gross": 2600, "refunds": 125, "net": 2475}]
    for state, net in (("partial", 75), ("refunded", 0), ("paid", 2400)):
        assert client.get(url, {"state": state}).context["totals"][0]["net"] == net
    assert not client.get(url, {"state": "sandbox"}).context["totals"]


@pytest.mark.django_db
def test_finance_reminder_queue(owner_client, monkeypatch):
    from apps.accounts.models import ListingOnboarding
    from apps.subscriptions import push
    from apps.subscriptions.models import (
        BillingConfiguration,
        OfflinePaymentSubmission,
        PaymentNotice,
        PushDevice,
    )

    admin, _ = owner_client
    now = timezone.now()
    country = Country.objects.create(code="KE", name="Kenya", currency="KES", enabled=True, listed_in_directory=True)
    city = City.objects.create(region=Region.objects.create(country=country, name="Coast"),
                               name="Mombasa", listed_in_directory=True)
    url = reverse("admin:finance")
    query = {"tab": "unpaid"}
    members = []
    for slug, label, audience in [("agency-diamond", "Agency Diamond", "organisation"),
                                  ("vip", "VIP", "individual")]:
        plan = MembershipPlan.objects.create(name=label, slug=slug, audience=audience, published=True)
        rate = plan.rates.create(country=country, amount=9500, duration_days=30, published=True)
        user = get_user_model().objects.create_user(slug+"@example.test", email_verified_at=now,
                                                   adult_policy_acknowledged_at=now)
        members.append(user)
        if audience == "organisation":
            MassageAgency.objects.create(name="Studio", city=city, owner=user, approved=True, publication_consent=True)
        else:
            Profile.objects.create(age_verified_at=timezone.now(), identity_verified_at=timezone.now(),owner=user, city=city, display_name="Member", paused=False, publication_consent=True,
                                   moderation_status=Profile.Moderation.APPROVED)
        ListingOnboarding.objects.create(owner=user, kind=audience, rate=rate, country=country)
    config = BillingConfiguration.objects.create(offline_enabled=True, offline_instructions="Local test desk")
    assert admin.post(reverse("admin:billing")+"?method=support", {
        "action": "options", "support_whatsapp": "+254700000000",
    }).status_code == 302
    config.refresh_from_db()
    assert config.offline_enabled and config.support_whatsapp == "+254700000000"
    assert len(admin.get(url, {**query, "tier": "vip"}).context["rows"]) == 1
    assert len(admin.get(url, {**query, "audience": "organisation"}).context["rows"]) == 1
    rows = admin.get(url, query).context["rows"]
    assert len(rows) == 2
    tokens = [row.token for row in rows]
    data = {"action": "remind", "reviewed": "on", "recipients": tokens}
    assert admin.post(url, {**data, "recipients": ["invalid"]}).status_code == 302
    assert not PaymentNotice.objects.exists()
    member = Client()
    member.force_login(user)
    monkeypatch.setattr(push, "delivery_key", lambda: "test")
    monkeypatch.setattr(push, "public_key", lambda key: "test")
    monkeypatch.setattr("apps.subscriptions.finance.delivery_key", lambda: "test")
    with override_settings(ROOT_URLCONF="config.urls"):
        def register(endpoint):
            return member.post("/api/v1/notifications/device/", {"endpoint": endpoint, "enabled": True},
                               content_type="application/json")
        assert register("https://invalid.example.test/bad").status_code == 400
        assert register("https://fcm.googleapis.com/fcm/send/test-only-000").status_code == 204
    assert admin.post(url, data).status_code == 302
    assert admin.post(url, data).status_code == 302
    assert PaymentNotice.objects.count() == 2
    sent = []
    monkeypatch.setattr(push, "notify", lambda device, key: sent.append(device.pk) or True)
    push.dispatch()
    push.dispatch()
    assert sent == [PushDevice.objects.get().pk]
    with override_settings(ROOT_URLCONF="config.urls", WEB_PUSH_PRIVATE_KEY="mock"):
        device = PushDevice.objects.get()
        state = {"endpoint": device.endpoint, "enabled": False, "check": True}
        def subscribed(browser):
            return browser.post("/api/v1/notifications/device/", state, content_type="application/json").json()["enabled"]
        assert subscribed(member)
        second = Client()
        second.force_login(user)
        assert not subscribed(second)
        PaymentNotice.objects.create(owner=user, event="receipt-999", title="Receipt", message="Ready")
        push.dispatch()
        push.dispatch()
        assert sent == [device.pk, device.pk]
        assert member.post("/api/v1/auth/logout/").status_code == 204
        assert not PushDevice.objects.exists()
        member.force_login(user)
        assert not subscribed(member)
    with override_settings(ROOT_URLCONF="config.urls"):
        notice = next(row for row in member.get("/api/v1/notifications/").json()["results"] if "plan=vip" in row["link"])
        assert "plan=vip" in notice["link"] and notice["support"] == "/contact"
        assert notice["whatsapp"] == "https://wa.me/254700000000"
    payment = OfflinePaymentSubmission.objects.create(owner=user, rate=rate, plan_name="VIP", amount=9500,
                                                      term_days=30, reference="REVIEW111", till_number="123456")
    assert len(admin.get(url, query).context["rows"]) == 1
    decision = {"payment": payment.pk, "reference": payment.reference, "reason": "Please check"}
    assert admin.post(url, {**decision, "action": "reject"}).status_code == 302
    assert admin.post(url, {**decision, "action": "reopen"}).status_code == 302
    payment.refresh_from_db()
    assert payment.rejected_at is None
    assert len(admin.get(url, {"tier": "vip", "channel": "till", "state": "pending"}).context["rows"]) == 1
    assert admin.post(url, {**decision, "action": "confirm", "matched": "on", "paid_at": now.isoformat(),
                            "amount": "9500"}).status_code == 302
    assert Subscription.objects.filter(owner=user, status="active").exists()
    MassageAgency.objects.filter(owner=members[0]).update(approved=False)
    assert not admin.get(url, query).context["rows"]
    PaymentNotice.objects.update(created_at=now - timedelta(days=4))
    assert admin.post(url, data).status_code == 302
    assert PaymentNotice.objects.filter(reminder_rate__isnull=False).count() == 2
    with override_settings(ROOT_URLCONF="config.urls"):
        assert all(item["link_label"] != "Pay now" for item in member.get("/api/v1/notifications/").json()["results"])


@pytest.mark.django_db
def test_console_header_filters_preserve_scope_and_detail_actions(owner_client):
    admin, staff = owner_client
    now = timezone.now()
    user = get_user_model().objects.create_user(
        "listing@example.test", google_subject="fixture-subject", email_verified_at=now,
    )
    other = get_user_model().objects.create_user("second@example.test", terms_accepted_at=now, is_active=False)
    country = Country.objects.create(code="KE", name="Kenya", currency="KES")
    city = City.objects.create(region=Region.objects.create(name="Coast", country=country), name="Mombasa")
    agency = MassageAgency.objects.create(owner=user, city=city, name="Directory Studio", publication_consent=True)
    MassageAgency.objects.create(city=city, name="Second Studio")
    profile = Profile.objects.create(owner=other, city=city, display_name="Directory member")
    accounts = reverse("admin:accounts_user_changelist")
    agencies = reverse("admin:locations_massageagency_changelist")
    escorts = reverse("admin:profiles_profile_changelist")
    for route, obj, marker in (
        ("profiles_profile", profile, b"id_verified_birth_date"),
        ("locations_massageagency", agency, b"id_description"),
        ("accounts_user", other, b"id_is_active"),
    ):
        detail = reverse(f"admin:{route}_change", args=[obj.pk])
        response = admin.get(detail)
        assert response.status_code == 200
        assert b"record-banner" in response.content and marker in response.content
        assert reverse("admin:accounts_listingonboarding_changelist").encode() not in response.content
        assert Client().get(detail).status_code == 302
    assert not admin.get(accounts, {"q": staff.email}).context["cl"].result_list
    checks = [
        (accounts, {"signup": "email", "is_active__exact": "0"}, other, "verified"),
        (accounts, {"signup": "google", "email_verified_at__isempty": "0"}, user, "signup_method"),
        (agencies, {"publication": "review", "city__id__exact": city.pk}, agency, "approved"),
        (escorts, {"q": "Directory", "city__id__exact": city.pk}, profile, "membership"),
    ]
    for url, params, record, key in checks:
        assert Client().get(url, params).status_code == 302
        page = admin.get(url, {**params, "p": 1})
        assert list(page.context["cl"].result_list) == [record]
        assert f'popovertarget="options-{key}"'.encode() in page.content
        assert b'aria-label="Search records"' in page.content
        assert b'id="changelist-filter"' not in page.content
        assert b"Reset filters" in page.content
    assert not admin.get(agencies, {"publication": "live"}).context["cl"].result_list
    agency.approved = True
    agency.save(update_fields=["approved"])
    assert list(admin.get(agencies, {"publication": "private"}).context["cl"].result_list) == [agency]
    for route in ("accounts_listingonboarding_changelist", "profiles_profilereview_changelist",
                  "staff-directory", "activity-log", "profile-trash"):
        page = admin.get(reverse("admin:" + route))
        assert page.status_code == 200
        assert b'class="console-columns"' in page.content

    profile_url = reverse("admin:profiles_profile_change", args=[profile.pk])
    birth = "1995-04-11"
    payload = {"verified_birth_date": birth, "display_name": "Ignored", "_save": "1"}
    assert b"Enter a verified adult birth date" in admin.post(profile_url, payload).content
    Profile.objects.filter(pk=profile.pk).update(age_verified_at=now)
    assert admin.post(profile_url, payload).status_code == 302
    profile.refresh_from_db()
    assert str(profile.verified_birth_date) == birth and profile.display_name == "Directory member"
    account_url = reverse("admin:accounts_user_change", args=[other.pk])
    assert b"already uses this email" in admin.post(account_url, {"email": user.email, "_save": "1"}).content
    assert admin.post(account_url, {"email": other.email, "is_active": "on", "_save": "1"}).status_code == 302
    other.refresh_from_db()
    assert other.is_active and other.sessions_revoked_at


@pytest.mark.django_db
def test_overview_cards(owner_client):
    import re
    from html import unescape

    client, _ = owner_client
    country = Country.objects.create(code="KE", name="Kenya", currency="KES", listed_in_directory=True, enabled=True)
    city = City.objects.create(region=Region.objects.create(name="Coast", country=country), name="Mombasa",
                               listed_in_directory=True)
    area = Area.objects.create(city=city, name="Nyali")
    plan = MembershipPlan.objects.create(slug="vip", name="VIP")
    now = timezone.now()
    studio = get_user_model().objects.create_user(
        "studio@example.test", date_joined=now-timedelta(days=800), email_verified_at=now, adult_policy_acknowledged_at=now,
    )
    agency_plan = MembershipPlan.objects.create(slug="studio", name="Agency", audience="organisation")
    Subscription.objects.create(owner=studio, country=country, plan=agency_plan, starts_at=now,
                                ends_at=now + timedelta(days=30), status="active")
    MassageAgency.objects.create(owner=studio, city=city, name="Studio", approved=True, publication_consent=True)
    for index, amount in enumerate((950, 1900, 3200, 2500, 4050, 5500, 1450, 2600, 5000, 6300, 4600, 9500)):
        when = now - timedelta(days=index * 30)
        user = get_user_model().objects.create_user(
            f"dashboard-{index}@example.test", date_joined=when, email_verified_at=when, adult_policy_acknowledged_at=when,
        )
        term = Subscription.objects.create(owner=user, country=country, plan=plan,
                                           starts_at=when, ends_at=when + timedelta(days=30), status="active")
        MembershipReceipt.objects.create(subscription=term, reference=f"DEMO-{index:03}",
                                         amount=amount, paid_at=when, term_days=30)
        Profile.objects.create(age_verified_at=timezone.now(), identity_verified_at=timezone.now(),owner=user, display_name=f"Listing {index}", city=city, area=area,
                               moderation_status="approved", publication_consent=True, paused=False)
    sandbox = Subscription.objects.create(owner=user, country=country, plan=plan,
                                          starts_at=now, ends_at=now + timedelta(days=30), status="pending")
    MembershipReceipt.objects.create(subscription=sandbox, reference="DARAJA-SBX-TEST", amount=9999,
                                     paid_at=now, term_days=30)
    day = timezone.localdate().isoformat()
    page = client.get("/admin/", {"market": "KE", "start": day, "end": day})
    assert page.status_code == 200
    metrics = page.context["metrics"]
    assert metrics["received"] == "950" and metrics["receipt_count"] == 1
    assert len(metrics["recent"]) == 1 and metrics["recent"][0]["reference"] == "DEMO-000"
    assert metrics["live_total"] == metrics["live_agencies"] == 1
    assert metrics["segment_total"] == 2
    assert len(metrics["trend"]) == 12
    assert metrics["new_listings"] == 12
    for query, key in (("?tab=unpaid", "waiting"), ("?state=pending", "pending"), ("?tab=stk&state=review", "stk_review")):
        result = client.get(reverse("admin:finance") + query)
        assert result.context["rows"].paginator.count == metrics[key]
    html = page.content.decode()
    cards = re.findall(r'<a class="kpi (\w+)" href="([^"]+)"', html)
    counts = {"cash": 1, "terms": 2, "people": metrics["live_total"], "agencies": 1}
    assert len(cards) == 4
    for key, link in cards:
        target = client.get(unescape(link))
        assert target.status_code == 200
        assert target.context["cl"].result_count == counts[key]
    for link in re.findall(r'href="([^"]+(?:period_from|tier=)[^"]*)"', html):
        target = client.get(unescape(link))
        assert target.status_code == 200
        assert target.context["cl"].result_count == (12 if "profiles/profile" in link else 1)


@pytest.mark.django_db
def test_agency_presentation_and_reviewed_gallery(owner_client, monkeypatch, settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = str(tmp_path)
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.locations import gallery

    admin, _ = owner_client
    monkeypatch.setattr(gallery, "clean_photo", lambda data, square: b"safe-image")
    now = timezone.now()
    owner = get_user_model().objects.create_user(
        "gallery@example.test", email_verified_at=now, adult_policy_acknowledged_at=now,
    )
    city = City.objects.create(name="Coast", listed_in_directory=True, region=Region.objects.create(
        name="Coast", country=Country.objects.create(code="KE", name="Kenya", currency="KES",
                                                    enabled=True, listed_in_directory=True)))
    ListingOnboarding.objects.create(owner=owner, kind="organisation", agency_city=city,
                                     agency_contact_phone="+254712345678", step=5)
    agency = MassageAgency.objects.create(name="Studio", owner=owner, city=city, publication_consent=True, approved=True)
    plan = MembershipPlan.objects.create(name="Agency", slug="studio", audience="organisation")
    term = Subscription.objects.create(owner=owner, country_id="KE", plan=plan, starts_at=now,
                                       ends_at=now + timedelta(days=30), status="active")
    client, stranger = Client(), Client()
    client.force_login(owner)
    stranger.force_login(get_user_model().objects.create_user("stranger@example.test"))
    workspace = "/api/v1/agency-workspace/"
    uploads = workspace + "gallery/"
    public = f"/api/v1/massage-agencies/{agency.pk}/"
    settings, _ = PlatformSettings.objects.get_or_create(pk=1)
    settings.agency_photos = False
    settings.save()
    data = {"action": "presentation", "opening_hours": "Weekdays 09:00 - 17:00",
            "amenities": ["Wi-Fi"], "show_calls": False, "show_whatsapp": True}

    def upload(permission=True):
        return client.post(uploads, {"photo": SimpleUploadedFile("image.png", b"test"),
                                     "permission": permission, "cover": "true"})

    with override_settings(ROOT_URLCONF="config.urls"):
        assert not client.get(public).json()["contact"]
        assert upload().status_code == 403
        settings.agency_photos = True
        settings.save()
        assert upload(False).status_code == 400
        assert upload().status_code == 201
        assert upload().status_code == 400
        photo = agency.gallery.get()
        private = f"{uploads}{photo.pk}/"
        url = f"/api/v1/agency-gallery/{photo.pk}/"
        assert client.get(private).status_code == 200
        assert stranger.get(private).status_code == stranger.delete(private).status_code == 404
        assert client.get(url).status_code == 404
        assert client.get(public).json()["gallery"] == []
        assert client.post(workspace, {**data, "amenities": ["invalid"]}, content_type="application/json").status_code == 400
        assert client.post(workspace, data, content_type="application/json").status_code == 200
        assert client.get(public).status_code == 404
    manage = reverse("admin:locations_massageagency_manage", args=[agency.pk])
    edit = reverse("admin:locations_massageagency_change", args=[agency.pk])
    assert str(photo.pk).encode() in admin.get(edit).content
    assert b"Review photos" in admin.get(reverse("admin:locations_massageagency_changelist")).content
    assert admin.post(manage, {"action": "approve"}).status_code == 302
    assert admin.post(manage, {"action": "gallery", "photo_decision": f"approved:{photo.pk}"}).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        page = stranger.get(public).json()
        assert page["contact"] == {"phone": "+254712345678", "calls": False, "whatsapp": True}
        assert page["amenities"] == ["Wi-Fi"] and page["opening_hours"] == data["opening_hours"]
        assert page["cover"]["id"] == str(photo.pk) and page["gallery"] == [page["cover"]]
        assert client.get("/api/v1/massage-agencies/featured/").json()[0]["roster_count"] == 0
        cards = "/api/v1/massage-agencies/?cards=1"
        card = stranger.get(cards).json()["results"][0]
        assert card["cover"] == page["cover"] and card["roster_count"] == 0
        assert card["contact"] is None and card["gallery"] == []
        sample = agency.roster.create(display_name="Local illustration", status="review", preview_position=0,
                                      contact_source="agency", contact_phone="+254712345678")
        from django.db import IntegrityError, transaction

        from apps.locations.agency_workflows import reserved_slots
        assert reserved_slots(agency) == 0
        with pytest.raises(IntegrityError), transaction.atomic():
            agency.roster.filter(pk=sample.pk).update(status="active")
        assert client.get(public).json()["roster_count"] == 0
        workspace_url = "/api/v1/agency-workspace/"
        entry = client.get(workspace_url).json()["agency"]["entries"][0]
        assert entry["preview_position"] == 0
        assert client.post(workspace_url, {
            "action": "edit", "entry_id": sample.pk, "revision": entry["revision"],
            "display_name": "Updated illustration",
        }, content_type="application/json").status_code == 200
        sample.refresh_from_db()
        assert sample.display_name == "Updated illustration" and sample.permission_at is None
        assert client.post(workspace_url, {"action": "remove", "entry_id": sample.pk},
                           content_type="application/json").status_code == 200
        assert client.get(workspace_url).json()["agency"]["entries"] == []
        assert Client().get(url)["Cache-Control"] == "private, no-store"
        assert Client().post(public + "report/", {"media_id": str(photo.pk), "reason": "consent"}, content_type="application/json").status_code == 201
        case = ContentReport.objects.get(media_id=photo.pk)
        case.held = True
        case.save()
        assert stranger.get(public).json()["cover"] is None
        assert Client().get(url).status_code == 404
        case.held = False
        case.save()
        assert stranger.post("/api/v1/safety/withdraw/", {"scope": "agency"}, content_type="application/json").status_code in (403, 404)
        assert client.post("/api/v1/safety/withdraw/", {"scope": "agency"}, content_type="application/json").status_code == 204
        assert stranger.get(public).status_code == 404
        assert not ListingOnboarding.objects.get(owner=agency.owner).agency_consent
        assert Client().get(url).status_code == 404
        term.status = "suspended"
        term.save()
        assert stranger.get(cards).json()["results"] == []
        assert Client().get(url).status_code == 404
        assert client.delete(private).status_code == 204


@pytest.mark.django_db
def test_local_bang_spot_replacements(owner_client, monkeypatch, settings):
    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.test import RequestFactory

    from apps.locations.local_preview import ART, preview_file

    admin, _ = owner_client
    settings.DEBUG = True
    settings.ALLOWED_HOSTS = ["localhost", "testserver"]
    monkeypatch.setenv("LOCAL_AGENCY_PREVIEW", "bang-spot")
    monkeypatch.setattr("apps.profiles.photos.clean_photo", lambda data, square: b"cleaned")
    monkeypatch.setattr("apps.profiles.videos.validate_video", lambda data: b"encoded")
    now = timezone.now()
    owner = get_user_model().objects.create_user(
        "preview@example.test", email_verified_at=now, adult_policy_acknowledged_at=now,
    )
    country = Country.objects.create(code="KE", name="Kenya", currency="KES", enabled=True, listed_in_directory=True)
    region = Region.objects.create(country=country, name="Coast")
    city = City.objects.create(region=region, name="Mombasa", listed_in_directory=True)
    agency = MassageAgency.objects.create(pk=1, name="Bang Spot", owner=owner, city=city,
                                          publication_consent=True, approved=True)
    plan = MembershipPlan.objects.create(name="Agency", slug="preview", audience="organisation")
    Subscription.objects.create(owner=owner, country=country, plan=plan, starts_at=now,
                                ends_at=now + timedelta(days=30), status="active")
    agency.gallery.create(id=ART, illustrated=True, status="approved", cover=True, data=b"art")
    row = agency.roster.create(preview_position=0, display_name="Sample", status="review")
    client = Client()
    client.force_login(owner)
    manage = reverse("admin:locations_massageagency_manage", args=[1])
    admin.post(reverse("admin:settings-section", args=["media"]), {"agency_photos":"on", "agency_videos":"on"})
    for kind in ["main", "portfolio", "video"]:
        group = "videos" if kind == "video" else "photos"
        url = f"/api/v1/agency-workspace/{row.pk}/{group}/"

        def upload(**extra):
            fields = ({"title":"Sample", "video":SimpleUploadedFile("a.mp4", b"raw")} if kind == "video"
                      else {"kind":kind, "photo":SimpleUploadedFile("a.jpg", b"raw")})
            with override_settings(ROOT_URLCONF="config.urls"):
                return client.post(url, {**fields, "consent":True, **extra})

        def approve(item):
            assert admin.post(manage, {"action":"review_media", "entry_id":row.pk, "revision":1,
                                       "media_id":item, "previous":"pending", "decision":"approved"}).status_code == 302

        first = upload().json()["id"]
        approve(first)
        second = upload(replaces=first).json()["id"]
        assert upload(replaces=first).status_code == 400
        request = RequestFactory().get("/", HTTP_HOST="localhost")
        assert preview_file(request, first).status_code == 200
        from django.http import Http404
        with pytest.raises(Http404):
            preview_file(request, second)
        approve(second)
        assert preview_file(request, second).status_code == 200
        with pytest.raises(Http404):
            preview_file(request, first)
        with override_settings(DEBUG=False), pytest.raises(Http404):
            preview_file(request, second)
    row.refresh_from_db()
    assert not row.age_verified and not row.identity_verified and row.status == "review"


@pytest.mark.django_db
def test_console_review_alerts_are_private_and_opt_in(owner_client, monkeypatch):
    from django.test import Client

    from apps.announcements.models import ConsoleDevice
    from apps.profiles.models import Profile
    from config import review_alerts

    client, staff = owner_client
    profile = Profile.objects.create(owner=staff, display_name="Review fixture", moderation_status="approved",
                                     listing_edit={"status": "pending", "version": "test", "changes": {"display_name": "Hidden"}})
    assert Client().get("/admin/alerts/").status_code == 302
    assert client.get("/admin/session/", HTTP_X_CONSOLE_ACCOUNT="different").json() == {"signed_in": False}
    assert client.get("/admin/session/", HTTP_X_CONSOLE_ACCOUNT=str(staff.pk)).json() == {"signed_in": True}
    response = client.get("/admin/alerts/")
    assert response.json()["count"] == 1 and "no-store" in response["Cache-Control"]
    assert response.json()["items"][0]["url"] == reverse("admin:profiles_profile_change", args=[profile.pk])
    assert b"Hidden" not in response.content
    assert b"Review fixture" in client.get("/admin/").content
    assert client.get("/admin/manifest.webmanifest").json()["scope"] == "/admin/"
    assert b"showNotification" in client.get("/admin/sw.js").content
    url = "/admin/alerts/device/"
    data = {"endpoint": "https://web.push.apple.com/fixturetest", "enabled": True}
    monkeypatch.setattr(review_alerts, "delivery_key", lambda: None)
    assert client.post(url, data, content_type="application/json").status_code == 503
    monkeypatch.setattr(review_alerts, "delivery_key", lambda: object())
    assert client.post(url, data, content_type="application/json").status_code == 204
    assert ConsoleDevice.objects.get().owner == staff
    assert client.post(url, {**data, "check": True}, content_type="application/json").json()["enabled"]
    assert "no-store" in client.get("/admin/sw.js")["Cache-Control"]
    data["enabled"] = False
    assert client.post(url, data, content_type="application/json").status_code == 204
    assert not ConsoleDevice.objects.exists()

@pytest.mark.django_db
@override_settings(ROOT_URLCONF="config.urls", WEB_PUSH_PRIVATE_KEY="mock")
def test_push_device_expiry_and_stale_endpoints(monkeypatch):
    from unittest.mock import Mock
    from urllib.error import HTTPError

    from django.contrib.sessions.models import Session

    from apps.announcements.models import ConsoleDevice
    from apps.subscriptions import push
    from apps.subscriptions.models import PaymentNotice, PushDevice

    user = get_user_model().objects.create_user("device@example.test")
    browser = Client()
    browser.force_login(user)
    endpoint = "https://web.push.apple.com/testonly-12345"
    key = browser.session.session_key
    monkeypatch.setattr(push, "delivery_key", lambda: "test")
    monkeypatch.setattr(push, "public_key", lambda _: "test")
    monkeypatch.setattr(push.jwt, "encode", lambda *_args, **_kwargs: "test")
    transport = Mock()
    monkeypatch.setattr(push, "build_opener", lambda _: transport)
    url = "/api/v1/notifications/device/"
    data = {"endpoint": endpoint, "enabled": True}
    staff_device = ConsoleDevice.objects.create(owner=user, endpoint=endpoint)
    assert browser.post(url, data, content_type="application/json").status_code == 409
    staff_device.delete()
    assert browser.post(url, data, content_type="application/json").status_code == 204
    notice = PaymentNotice.objects.create(owner=user, event="receipt-10", title="Receipt", message="Ready")
    Session.objects.filter(pk=key).update(expire_date=timezone.now()-timedelta(seconds=5))
    push.dispatch()
    transport.open.assert_not_called()
    notice.refresh_from_db()
    assert notice.push_status == "skipped"
    browser.force_login(user)
    assert browser.post(url, data, content_type="application/json").status_code == 204
    transport.open.side_effect = HTTPError(endpoint, 410, "gone", {}, None)
    PaymentNotice.objects.create(owner=user, event="receipt-11", title="Receipt", message="Ready")
    push.dispatch()
    push.dispatch()
    transport.open.assert_called_once()
    assert not PushDevice.objects.exists()
    assert browser.get("/api/v1/notifications/").json()["unread"] == 2


@pytest.mark.django_db
def test_unlinked_request_must_match_a_real_target_and_history_survives_purge(owner_client):
    from apps.profiles.trash import purge_profile

    staff, owner = owner_client
    profile = Profile.objects.create(owner=owner)
    case = ContentReport.objects.create(scope="request", reason="withdraw", details="Named listing")
    url = reverse("admin:profiles_contentreport_change", args=[case.pk])
    decision = {"decision": "reviewing", "revision": 0, "action": "hold", "note": "Matched listing"}
    assert staff.post(url, {**decision, "target": "profile:no-such-profile"}).status_code == 400
    decision["target"] = f"profile:{profile.pk}"
    assert staff.post(url, decision).status_code == 302
    assert staff.post(url, decision).status_code == 400
    case.refresh_from_db()
    assert case.profile == profile and case.held and case.scope == "profile"
    queue = reverse("admin:profiles_contentreport_changelist")
    assert list(staff.get(queue, {"held__exact": "1", "scope__exact": "profile"}).context["cl"].result_list) == [case]
    purge_profile(profile)
    case.refresh_from_db()
    assert case.profile_id is None and case.decisions.get().action == "hold"
    assert staff.get(url).status_code == 200


@pytest.mark.django_db
def test_unsettled_payment_defers_purge_until_reconciled(owner_client):
    from apps.subscriptions.models import OfflinePaymentSubmission

    user = get_user_model().objects.create_user("pending-trash@example.test", is_active=False,
                                              trashed_at=timezone.now() - timedelta(days=31))
    item = OfflinePaymentSubmission.objects.create(
        owner=user, reference="PENDINGCASE", plan_name="Example", term_days=7, amount=500, till_number="123456",
    )
    purge_expired_trash()
    assert OfflinePaymentSubmission.objects.filter(pk=item.pk).exists()
    item.rejected_at = timezone.now()
    item.save()
    purge_expired_trash()
    assert not get_user_model().objects.filter(pk=user.pk).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("agency", [True, False])
def test_absa_confirmation_and_tax_records(owner_client, agency):
    from apps.locations.models import AgencyCapacityRequest
    from apps.subscriptions.models import OfflinePaymentSubmission, TaxDocumentLink
    from apps.subscriptions.owner_metrics import owner_overview

    admin, _ = owner_client
    finance = reverse("admin:finance")
    setup = reverse("admin:billing") + "?method=absa"
    register = finance + "?tab=documents"
    now = timezone.now()
    country = Country.objects.create(code="KE", name="Kenya", currency="KES", enabled=True, listed_in_directory=True)
    city = City.objects.create(region=Region.objects.create(country=country, name="Coast"),
                               name="Mombasa", listed_in_directory=True)
    audience = "organisation" if agency else "individual"
    plan = MembershipPlan.objects.create(name="Membership", slug="agency-diamond" if agency else "regular",
                                         audience=audience, published=True)
    plan.rates.create(country=country, amount=9500, duration_days=30, published=True)
    user = get_user_model().objects.create_user("finance@example.test", email_verified_at=now, adult_policy_acknowledged_at=now)
    if agency:
        MassageAgency.objects.create(name="Studio", city=city, owner=user)
        ListingOnboarding.objects.create(owner=user, kind="organisation", agency_city=city, step=5)
    else:
        Profile.objects.create(owner=user, city=city, display_name="Member")
    client = Client()
    client.force_login(user)
    selection = {"plan": plan.slug, "days": 30, "country": "KE"}
    api = "/api/v1/billing/me/mpesa-till/"
    form = {"action": "save-absa", "absa_enabled": "on", "absa_account": "00123456789",
            "absa_beneficiary": "Test Only Ltd"}
    assert admin.post(setup, dict(form, absa_account="ABCD#")).status_code == 200
    with override_settings(ROOT_URLCONF="config.urls"):
        assert "absa" not in client.get(api, selection).json()
    assert admin.post(setup, form).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        assert Client().get(api, selection).status_code in (401, 403)
        method = client.get(api, selection).json()["absa"]
        assert method["absa_account"] == "00123456789"
        payload = {**selection, **method, "reference": "ABTEST1234"}

        def send(**changes):
            return client.post(api, {**payload, **changes}, content_type="application/json")

        assert send(absa_account="999999").status_code == 409
        assert send(absa_beneficiary="Other").status_code == 409
        assert send(till="123456").status_code == 400
        assert send(amount="5").status_code == 409
        assert send().status_code == 200
        assert send().status_code == 200
    item = OfflinePaymentSubmission.objects.get(owner=user)
    assert item.channel == "Absa"
    assert item.reference.encode() in admin.get(finance, {"channel": "absa"}).content
    assert item.reference.encode() not in admin.get(finance, {"channel": "till"}).content
    assert item.reference.encode() not in admin.get(register).content
    decision = {"action": "confirm", "reference": item.reference, "payment": item.pk,
                "amount": "9500.00", "paid_at": now.isoformat(), "matched": "on"}
    assert admin.post(finance, decision).status_code == 302
    receipt = MembershipReceipt.objects.get(reference=item.reference)
    assert receipt.recorded_method == "Absa transfer"
    detail = reverse("admin:subscriptions_membershipreceipt_change", args=[receipt.pk])
    assert b"Match eTIMS invoice" in admin.get(detail).content
    from unittest.mock import patch

    from apps.subscriptions.receipt_image import QRCode

    with patch.object(QRCode, "addData", autospec=True, side_effect=QRCode.addData) as payload_spy:
        image = admin.get(reverse("admin:receipt_image", args=[receipt.pk]))
        assert image.status_code == 200 and image["Cache-Control"] == "private, no-store"
        assert b"".join(image.streaming_content).startswith(b"\x89PNG")
        assert payload_spy.call_count == 1
        assert payload_spy.call_args.args[1:] == (f"RECEIPT R-{receipt.pk:08d}",)
    assert admin.post(finance, decision).status_code == 404
    assert b"Absa transfer" in admin.get(register).content
    data = {"payment": receipt.pk, "number": "INV-TEST/123", "verified": "on"}
    assert admin.post(register, data).status_code == 302
    admin.post(register, dict(data, number="STALE"))
    assert TaxDocumentLink.objects.get().number == data["number"]
    assert b"ABTEST1234" not in admin.get(register+"&pending=1").content
    assert Client().get(register).status_code == 302
    with override_settings(ROOT_URLCONF="config.urls"):
        history = client.get("/api/v1/billing/me/receipts/").content
        assert b"Absa transfer" in history and b"INV-TEST" not in history and b"00123456789" not in history
    assert owner_overview({})["net_receipts"] == "9,500"
    if agency:
        extra = AgencyCapacityRequest.objects.create(
            agency=user.massageagency, term=receipt.subscription, currency="KES", quoted_amount=500,
            requested_limit=11, status="paid", paid_at=now, payment_reference="EXTRA1111")
        assert owner_overview({})["net_receipts"] == "10,000"
        assert b"EXTRA1111" in admin.get(register+"&source=capacity").content
        admin.post(register+"&source=capacity", dict(data, payment=extra.pk))
        assert not TaxDocumentLink.objects.filter(capacity=extra).exists()
    receipt.refunded_amount = 500
    receipt.refunded_at = timezone.now()
    receipt.save()
    admin.post(register+"&source=refund", dict(data, number="CREDIT-TEST"))
    assert TaxDocumentLink.objects.filter(receipt=receipt, kind="credit").exists()
    assert owner_overview({})["net_receipts"] == ("9,500" if agency else "9,000")


@pytest.mark.django_db
def test_revenue_sources_periods_references_and_receipt_identity(owner_client, monkeypatch):
    import csv
    from datetime import UTC, datetime
    from decimal import Decimal

    from apps.subscriptions.models import TaxDocumentLink

    admin, _ = owner_client
    url = reverse("admin:finance") + "?tab=revenue"
    monkeypatch.setattr(timezone, "now", lambda: datetime(2026, 11, 10, 9, tzinfo=UTC))
    ke = Country.objects.create(code="KE", name="Kenya", currency="KES")
    tz = Country.objects.create(code="TZ", name="Tanzania", currency="TZS")
    start = datetime(2026, 10, 31, 21, tzinfo=UTC)
    company = PlatformSettings.objects.create(pk=1, operator_name="Example Company", support_email="help@example.test")
    plan = MembershipPlan.objects.create(name="Diamond", slug="diamond", audience="organisation")

    def paid(ref, when, market=ke):
        term = Subscription.objects.create(country=market, plan=plan, starts_at=when,
                                           ends_at=when + timedelta(days=30), status="active")
        return MembershipReceipt.objects.create(
            subscription=term, paid_at=when, term_days=30, amount=Decimal("9000.65"),
            reference=ref, recorded_method="Bank PayBill",
        )

    first = paid("OLD", start - timedelta(seconds=1))
    receipt = paid("=SENSITIVE", start)
    paid("OUTSIDE", start, tz)
    paid("DARAJA-SBX-IGNORE", start)
    company.operator_name = "New company"
    company.support_email = "new@example.test"
    company.save()
    plan.name = "Updated name"
    plan.save()
    first.refunded_amount = Decimal("25.25")
    first.refunded_at = start + timedelta(hours=3)
    first.save()
    first.refresh_from_db()
    assert (first.issuer_name, first.issuer_email, first.issued_plan) == (
        "Example Company", "help@example.test", "Diamond")
    TaxDocumentLink.objects.create(receipt=receipt, number="INV-111", kind="invoice")
    TaxDocumentLink.objects.create(receipt=first, number="CN-12", kind="credit")
    AgencyCapacityRequest.objects.create(
        term=receipt.subscription, status="paid", quoted_amount=500, currency="KES",
        requested_limit=11, paid_at=start + timedelta(minutes=3), payment_reference="EXTRA111",
    )
    page = admin.get(url)
    assert page.status_code == 200
    assert b"New company" in page.content and b"9,475.40" in page.content
    totals = page.context["totals"]
    assert totals.count == 3 and totals.unmatched == 1
    assert totals.net == Decimal("9475.40")
    assert b"no-store" in page["Cache-Control"].encode()
    response = admin.get(url + "&download=csv")
    assert "no-store" in response["Cache-Control"]
    raw = b"".join(response.streaming_content).decode()
    assert "OUTSIDE" not in raw and "DARAJA" not in raw and "example.test" not in raw
    rows = list(csv.DictReader(raw.splitlines()))
    assert [line["Payment reference"] for line in rows] == ["'=SENSITIVE", "EXTRA111", "OLD"]
    assert [line["eTIMS reference"] for line in rows] == ["INV-111", "", "CN-12"]
    assert [line["Signed amount"] for line in rows] == ["9000.65", "500.00", "-25.25"]
    assert rows[0]["Time (EAT)"] == "2026-11-01 00:00:00" and rows[0]["Plan"] == "Diamond"
    prior = admin.get(url + "&start=2026-10-31&end=2026-10-31")
    assert prior.context["totals"].net == Decimal("9000.65")
    assert admin.get(url + "&start=2026-10-01&end=2026-11-10").context["totals"].net == Decimal("18476.05")
    assert admin.get(url + "&start=2026-11-10&end=2026-11-01&download=csv").status_code == 400
    assert admin.get(url + "&start=bad&end=bad").status_code == 400
    assert admin.post(url, {}).status_code == 405
    assert Client().get(url + "&download=csv").status_code == 302
    monkeypatch.setattr("config.staff_access.console_role", lambda user: "support")
    assert admin.get(url + "&download=csv").status_code == 403
