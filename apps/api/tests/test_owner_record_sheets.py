from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.accounts.models import ListingOnboarding
from apps.locations.models import (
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
def test_self_deleted_account_is_restorable_and_its_paid_data_purges(owner_client):
    staff, _ = owner_client
    member = get_user_model().objects.create_user("trash-account@example.test")
    country = Country.objects.create(code="XZ", name="Test market", enabled=True, currency="KES")
    city = City.objects.create(region=Region.objects.create(country=country, name="Region"), name="City")
    Profile.objects.create(owner=member, display_name="Account trash fixture", paused=False, city=city)
    agency = MassageAgency.objects.create(owner=member, city=city, name="Agency fixture", approved=True)
    now = timezone.now()
    term = Subscription.objects.create(owner=member, country=country, starts_at=now, ends_at=now + timedelta(days=7))
    receipt = MembershipReceipt.objects.create(subscription=term, reference="TRASH-QA", amount=500, term_days=7)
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
    assert not Subscription.objects.filter(pk=term.pk).exists()
    assert not MembershipReceipt.objects.filter(pk=receipt.pk).exists()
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
    profile = Profile.objects.create(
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
    renewal_fields = {**fields, "manual-reference": "test-till-002"}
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
    assert b"TEST-TILL-002</a>" in scheduled.content
    assert b"Renewal" in scheduled.content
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
    profile = Profile.objects.create(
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
    profile = Profile.objects.create(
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
@pytest.mark.parametrize("use_paybill", [False, True])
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
        setup = {"action": "save-paybill", "paybill_number": "123450", "paybill_enabled": "on"}
        assert owner.post(billing, setup).status_code == 200
        assert "paybill" not in customer.get(checkout, selection).json()
        assert owner.post(billing, {**setup, "paybill_account": "00123456"}).status_code == 302
        methods = customer.get(checkout, selection).json()
        assert methods["paybill"] == {"paybill": "123450", "account": "00123456", "amount": "400.00", "currency": "KES"}
        assert methods["method"]["till"] == "123456"
        data.pop("till")
        data.update(paybill="123450", account="00123456")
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
        assert OfflinePaymentSubmission.objects.get().paybill_account == "00123456"
    assert not MembershipReceipt.objects.filter(reference="RENEWALTILL").exists()
    pending = customer.get("/api/v1/billing/me/receipts/").json()["pending"]
    assert [(item["reference"], item["amount"]) for item in pending] == [("RENEWALTILL", "400.00")]
    member.refresh_from_db()
    assert member.last_activity_at is not None
    assert owner.get(billing).context["submissions"][0].confirmed is False

    plan.archived = True
    plan.discount_percent = 0
    plan.save(update_fields=["archived", "discount_percent"])
    assert customer.get(checkout, selection).json() == {"method": None}
    assert b"Record renewal" in owner.get(reverse("admin:profiles_profile_changelist")).content
    payment = reverse("admin:profile-hold", args=[profile.pk, "record-payment"])
    response = owner.post(payment, {
        "manual-rate": rate.pk, "manual-reference": "RENEWALTILL",
        "manual-amount": "400.00", "manual-paid_at": now.isoformat(),
    }, headers={"Accept": "application/json"})
    assert response.status_code == 200, response.content
    receipt = MembershipReceipt.objects.get(reference="RENEWALTILL")
    assert correct("RENEWALTILL", "toolate123").status_code == 409
    assert receipt.amount == 400
    assert receipt.subscription.starts_at == term.ends_at
    assert receipt.subscription.ends_at == term.ends_at + timedelta(days=7)
    assert owner.get(billing).context["submissions"][0].confirmed is True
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
    assert b"View receipt" in client.get(billing).content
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
