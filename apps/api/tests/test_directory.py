from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib import admin
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import RequestFactory, override_settings
from django.urls import clear_url_caches
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.test import APIClient

from apps.accounts.models import ListingOnboarding, PlatformSettings
from apps.announcements.models import Announcement, ListingExpiryNotice
from apps.locations.agency_workflows import change_capacity, roster_limit
from apps.locations.directory_data import TOWNS
from apps.locations.models import Area, City, Country, MassageAgency, Region
from apps.profiles.models import (
    ContentReport,
    IntroductionTemplate,
    ListingService,
    Profile,
    ProfilePhoto,
    ProfileReview,
    ProfileVideo,
    birthday_cutoff,
)
from apps.subscriptions.models import (
    MembershipPlan,
    MembershipRate,
    MembershipReceipt,
    Subscription,
)
from apps.subscriptions.tasks import expire_memberships, remind_expiring_listings
from apps.subscriptions.views import PricingPreviewList


@pytest.fixture
def eligible():
    now = timezone.now()
    owner = get_user_model().objects.create_user(
        email="fixture@example.test",
        email_verified_at=now,
        adult_policy_acknowledged_at=now,
    )
    country = Country.objects.create(
        code="KE", name="Kenya", currency="KES", enabled=True
    )
    region = Region.objects.create(country=country, name="Nairobi City County")
    city = City.objects.create(region=region, name="Nairobi")
    profile = Profile.objects.create(
        owner=owner,
        city=city,
        display_name="Fixture",
        introduction="Reading and hiking.",
        age_verified_at=now,
        identity_verified_at=now,
        publication_consent=True,
        paused=False,
        moderation_status=Profile.Moderation.APPROVED,
    )
    subscription = Subscription.objects.create(
        plan=MembershipPlan.objects.create(slug="fixture-base", name="Fixture"),
        owner=owner,
        country=country,
        status=Subscription.Status.ACTIVE,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=1),
    )
    return {
        "profile": profile,
        "owner": owner,
        "country": country,
        "subscription": subscription,
    }


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("object_name", "field", "value"),
    [
        ("owner", "is_active", False),
        ("owner", "email_verified_at", None),
        ("owner", "adult_policy_acknowledged_at", None),
        ("country", "enabled", False),
        ("profile", "city", None),
        ("profile", "paused", True),
        ("profile", "age_verified_at", None),
        ("profile", "identity_verified_at", None),
        ("profile", "publication_consent", False),
        ("profile", "display_name", ""),
        ("profile", "moderation_status", Profile.Moderation.DRAFT),
        ("subscription", "status", Subscription.Status.REFUNDED),
    ],
)
def test_each_gate_hides_profile_from_list_and_detail(
    eligible, object_name, field, value
):
    client = APIClient()
    detail = f"/api/v1/profiles/{eligible['profile'].pk}/"
    slug_detail = f"/api/v1/profiles/by-slug/{eligible['profile'].slug}/"
    assert client.get(detail).status_code == 200
    assert client.get(slug_detail).json()["id"] == str(eligible["profile"].pk)
    target = eligible[object_name]
    setattr(target, field, value)
    target.save(update_fields=[field])
    assert client.get(detail).status_code == 404
    assert client.get(slug_detail).status_code == 404
    assert client.get("/api/v1/profiles/").json()["count"] == 0


@pytest.mark.django_db
def test_profile_slug_is_assigned_to_a_named_draft_and_stays_stable(eligible):
    owner = get_user_model().objects.create_user(email="another-fixture@example.test")
    profile = Profile.objects.create(owner=owner)
    assert profile.slug is None
    profile.display_name = eligible["profile"].display_name
    profile.save(update_fields=["display_name"])
    assert profile.slug == "fixture-2"
    profile.display_name = "A different name"
    profile.save(update_fields=["display_name"])
    profile.refresh_from_db()
    assert profile.slug == "fixture-2"


@pytest.mark.django_db
def test_expiry_notifications_use_continuous_term_and_are_private(eligible):
    profile = eligible["profile"]
    current = eligible["subscription"]
    next_term = Subscription.objects.create(
        owner=eligible["owner"], country=eligible["country"], status=Subscription.Status.ACTIVE,
        plan=current.plan, starts_at=current.ends_at, ends_at=current.ends_at + timedelta(days=7),
    )
    remind_expiring_listings()
    assert not ListingExpiryNotice.objects.exists()

    next_term.status = Subscription.Status.CANCELLED
    next_term.save(update_fields=["status"])
    remind_expiring_listings()
    remind_expiring_listings()
    reminder = ListingExpiryNotice.objects.get(profile=profile, expires_at=current.ends_at)
    announcement = Announcement.objects.create(title="Member update", message="Updates.", published=True)
    client = APIClient()
    assert client.get("/api/v1/notifications/").status_code == 403
    client.force_login(eligible["owner"])
    inbox = client.get("/api/v1/notifications/?limit=1").json()
    assert inbox["unread"] == 2 and inbox["has_more"]
    assert inbox["results"][0]["kind"] == "announcement"
    assert client.get("/api/v1/notifications/?limit=1&offset=1").json()["results"][0]["kind"] == "renewal"
    for kind, item in (("announcement", announcement), ("renewal", reminder)):
        assert client.post(f"/api/v1/notifications/{kind}/{item.pk}/read/").status_code == 204
    assert client.get("/api/v1/notifications/").json()["unread"] == 0

    current.status = Subscription.Status.CANCELLED
    current.save(update_fields=["status"])
    override_end = timezone.now() + timedelta(days=3)
    Profile.objects.filter(pk=profile.pk).update(
        publication_payment_override=True, publication_override_ends_at=override_end,
    )
    remind_expiring_listings()
    assert ListingExpiryNotice.objects.filter(profile=profile, expires_at=override_end).exists()
    other = get_user_model().objects.create_user(email="other-reminder-member@example.test")
    client.force_login(other)
    assert client.post(f"/api/v1/notifications/renewal/{reminder.pk}/read/").status_code == 404
    other_inbox = client.get("/api/v1/notifications/").json()
    assert other_inbox["unread"] == 1 and [item["kind"] for item in other_inbox["results"]] == ["announcement"]


@pytest.mark.django_db
def test_membership_boundaries_and_expiry_task(eligible):
    profile = eligible["profile"]
    membership = eligible["subscription"]
    owner = APIClient()
    owner.force_login(eligible["owner"])
    draft_url = "/api/v1/profile/me/"
    active = owner.get(draft_url).json()
    assert (
        active["active_membership"]
        and active["publication_ready"]
        and active["published"]
    )
    paused = owner.put(draft_url, {"paused": True}, format="json").json()
    assert not paused["published"] and paused["publication_ready"]
    assert paused["membership_ends_at"] == active["membership_ends_at"]
    assert owner.put(draft_url, {"paused": False}, format="json").json()["published"]
    # Membership started before the two independent checks were recorded.
    assert Profile.objects.published(membership.starts_at).count() == 0
    assert Profile.objects.published(profile.age_verified_at).count() == 1
    assert Profile.objects.published(membership.ends_at).count() == 0
    membership.ends_at = timezone.now() - timedelta(seconds=1)
    membership.save(update_fields=["ends_at"])
    assert APIClient().get(f"/api/v1/profiles/{profile.pk}/").status_code == 404
    assert not owner.put(draft_url, {"paused": False}, format="json").json()["published"]
    expire_memberships()
    expire_memberships()
    membership.refresh_from_db()
    assert membership.status == Subscription.Status.EXPIRED
    expired = owner.get(draft_url).json()
    assert expired["membership_ends_at"] and not expired["active_membership"]
    assert not expired["publication_ready"] and not expired["published"]


@pytest.mark.django_db
@pytest.mark.parametrize("tier", ["vip", "vvip", ""])
def test_paid_membership_bonus_and_queued_renewal(eligible, tier):
    owner = APIClient(enforce_csrf_checks=True)
    owner.force_login(eligible["owner"])
    at = timezone.now()
    term = eligible["subscription"]
    plan = MembershipPlan.objects.create(slug=tier or "regular", name="Test plan", directory_tier=tier)
    term.plan = plan
    term.save(update_fields=["plan"])
    receipt = MembershipReceipt.objects.create(
        subscription=term, reference="BONUS-FIRST", amount=500, term_days=2, paid_at=at,
    )
    next_term = Subscription.objects.create(
        owner=term.owner, country=term.country, plan=plan, status=Subscription.Status.ACTIVE,
        starts_at=term.ends_at, ends_at=term.ends_at + timedelta(days=7),
    )
    next_receipt = MembershipReceipt.objects.create(
        subscription=next_term, reference="BONUS-RENEWED", amount=500, term_days=7, paid_at=at,
    )
    previous_end = next_term.ends_at
    detail = "/api/v1/profile/me/"
    claim = f"{detail}membership-bonus/"
    csrf = owner.get("/api/v1/auth/session/").json()["csrf_token"]
    headers = {"HTTP_X_CSRFTOKEN": csrf}
    assert owner.post(claim, {"receipt_id": receipt.pk}, format="json").status_code == 403
    saved = owner.get(detail).json()
    assert parse_datetime(saved["membership_ends_at"]) == previous_end
    assert owner.post(claim, {"receipt_id": next_receipt.pk}, format="json", **headers).status_code == 409
    result = owner.post(claim, {"receipt_id": receipt.pk}, format="json", **headers)
    if not tier:
        assert saved["membership_bonus"] is None
        assert result.status_code == 409
        return
    assert saved["membership_bonus"] == {"receipt_id": receipt.pk, "days": 3, "claimed": False}
    assert result.status_code == 200 and result.json()["membership_bonus"]["claimed"]
    assert owner.post(claim, {"receipt_id": receipt.pk}, format="json", **headers).json() == result.json()
    term.refresh_from_db()
    next_term.refresh_from_db()
    assert term.ends_at == next_term.starts_at
    assert next_term.ends_at == previous_end + timedelta(days=3)
    assert Profile.objects.published(at=next_term.starts_at).filter(pk=eligible["profile"].pk).exists()


@pytest.mark.django_db
def test_draft_permissions_and_invalidation(eligible):
    client = APIClient()
    endpoint = "/api/v1/profile/me/"
    assert client.get(endpoint).status_code == 403
    other = get_user_model().objects.create_user("other@example.test")
    client.force_login(other)
    assert client.get(endpoint).json() is None
    assert (
        client.put(
            endpoint,
            {"display_name": "One", "moderation_status": "approved", "paused": False},
            format="json",
        ).json()["moderation_status"]
        == "draft"
    )
    public = eligible["profile"]
    assert Profile.objects.published().filter(pk=public.pk).exists()
    client.force_login(eligible["owner"])
    saved = client.put(endpoint, {"display_name": "Revised"}, format="json").json()
    assert saved["edit_status"] == "pending" and saved["published"]
    assert Profile.objects.published().get().display_name == "Fixture"
    public.refresh_from_db()
    old = public.listing_edit["version"]
    assert client.put(endpoint, {"display_name": "Second"}, format="json").status_code == 200
    review_edit(public, version=old)
    review_edit(public, decision="reject")
    assert client.get(endpoint).json()["edit_status"] == "rejected"
    assert Profile.objects.published().get().display_name == "Fixture"
    assert client.delete(endpoint).status_code == 204
    assert client.get(endpoint).json() is None
    assert Profile.objects.filter(owner=other).count() == 1


@pytest.mark.django_db
def test_submit_saved_draft_and_revise_rejection(eligible):
    draft = eligible["profile"]
    Profile.objects.filter(pk=draft.pk).update(
        moderation_status=Profile.Moderation.DRAFT,
        age_verified_at=None,
        identity_verified_at=None,
        publication_consent=False,
    )
    eligible["subscription"].delete()
    client = APIClient(enforce_csrf_checks=True)
    endpoint = "/api/v1/profile/me/submit/"
    assert client.post(endpoint).status_code == 403
    client.force_login(eligible["owner"])
    assert client.post(endpoint).status_code == 403
    csrf = client.get("/api/v1/auth/session/").json()["csrf_token"]
    header = {"HTTP_X_CSRFTOKEN": csrf}
    response = client.post(endpoint, {}, format="json", **header)
    assert response.status_code == 200
    assert response.json()["moderation_status"] == "pending"
    assert response.json()["age_verified_at"] is None
    assert response.json()["identity_verified_at"] is None
    assert response.json()["publication_consent"] is False
    assert response.json()["active_membership"] is False
    assert response.json()["published"] is False
    assert client.post(endpoint, **header).json()["moderation_status"] == "pending"
    for state, expected in (
        (Profile.Moderation.REJECTED, "draft"),
        (Profile.Moderation.RESTRICTED, "restricted"),
    ):
        Profile.objects.filter(pk=draft.pk).update(moderation_status=state)
        assert client.post(endpoint, **header).status_code == 409
        response = client.put(
            "/api/v1/profile/me/",
            {"introduction": f"Revised {state}."},
            format="json",
            **header,
        )
        assert response.json()["moderation_status"] == expected
        assert response.json()["display_name"] == draft.display_name


@pytest.mark.django_db
def test_development_profile_admin_records_separate_decisions(eligible, monkeypatch):
    profile = eligible["profile"]
    profiles = Profile.objects.filter(pk=profile.pk)
    profiles.update(
        age_verified_at=None, identity_verified_at=None, moderation_status="draft"
    )
    profile_admin = admin.site._registry[Profile]
    operator = get_user_model().objects.create_user(
        "reviewer@example.test", is_active=True, is_staff=True, is_superuser=True
    )
    request = RequestFactory().post("/admin/")
    request.user = operator
    monkeypatch.setattr(profile_admin, "message_user", lambda *args: None)
    profile_admin.approve_review(request, profiles)
    profile.refresh_from_db()
    assert profile.moderation_status == "draft"
    profile_admin.record_adult_age(request, profiles)
    profile.refresh_from_db()
    assert profile.age_verified_at
    assert profile.identity_verified_at is None
    profile.verified_birth_date = birthday_cutoff(timezone.localdate(), 25)
    profile.full_clean()
    profile_admin.save_model(request, profile, None, True)
    profiles.update(moderation_status="pending")
    profile_admin.reject_review(request, profiles)
    profile.refresh_from_db()
    assert profile.moderation_status == "rejected"
    profiles.update(moderation_status="pending")
    profile_admin.approve_review(request, profiles)
    assert not profiles.published().exists()
    profile_admin.record_identity(request, profiles)
    assert profiles.published().exists()
    assert (
        LogEntry.objects.filter(user=operator, object_id=str(profile.pk)).count() == 4
    )
    request.user = eligible["owner"]
    with pytest.raises(PermissionDenied):
        profile_admin.record_identity(request, profiles)


@pytest.mark.django_db
def test_profile_sheet_shows_term_and_staff_holds(eligible, monkeypatch, settings):
    settings.ROOT_URLCONF = "config.owner_urls"
    settings.DEBUG = True
    clear_url_caches()
    profile = eligible["profile"]
    subscription = eligible["subscription"]
    now = timezone.now()
    plan = MembershipPlan.objects.create(
        slug="vip", name="VIP", audience=MembershipPlan.Audience.INDIVIDUAL
    )
    subscription.plan = plan
    subscription.starts_at = now - timedelta(days=1)
    subscription.ends_at = now + timedelta(days=6)
    subscription.save()
    MembershipReceipt.objects.create(
        subscription=subscription,
        reference="term-weekly",
        amount="1050.00",
        term_days=7,
    )
    ContentReport.objects.create(
        profile=profile, reason=ContentReport.Reason.IMPERSONATION
    )
    profile_admin = admin.site._registry[Profile]
    operator = get_user_model().objects.create_user(
        "holds@example.test", is_active=True, is_staff=True, is_superuser=True
    )
    request = RequestFactory().post("/admin/profiles/profile/")
    request.user = operator
    monkeypatch.setattr(profile_admin, "message_user", lambda *args: None)
    listed = profile_admin.get_queryset(request).get(pk=profile.pk)
    assert "Weekly" in profile_admin.membership(listed)
    assert "VIP" in profile_admin.membership(listed)
    assert "Impersonation" in profile_admin.reports(listed)
    saved_plan = MembershipPlan.objects.create(
        slug="regular-draft",
        name="Regular saved",
        audience=MembershipPlan.Audience.INDIVIDUAL,
    )
    saved_rate = MembershipRate.objects.create(
        plan=saved_plan, country=subscription.country, duration_days=30, amount=900
    )
    ListingOnboarding.objects.create(owner=profile.owner, rate=saved_rate)
    profile.moderation_status = Profile.Moderation.DRAFT
    profile.save(update_fields=["moderation_status"])
    saved_listing = profile_admin.get_queryset(request).get(pk=profile.pk)
    assert "VIP" in profile_admin.membership(saved_listing)
    assert "Regular saved" not in profile_admin.membership(saved_listing)
    Subscription.objects.filter(pk=subscription.pk).update(status=Subscription.Status.EXPIRED)
    saved_listing = profile_admin.get_queryset(request).get(pk=profile.pk)
    assert "Selected · 30 days" in profile_admin.membership(saved_listing)
    assert 'title="Regular saved"' in profile_admin.membership(saved_listing)
    assert "30 days" in profile_admin.membership(saved_listing)
    Subscription.objects.filter(pk=subscription.pk).update(status=Subscription.Status.ACTIVE)
    profile.moderation_status = Profile.Moderation.APPROVED
    profile.save(update_fields=["moderation_status"])
    assert f'aria-controls="manage-{profile.pk}"' in profile_admin.row_actions(listed)
    management = profile_admin.profile_summary(listed)
    assert "Suspend" in management
    assert "Unpublish profile" in management
    assert 'tone-pause" data-confirm' in management
    assert "Pause profile" not in management

    profile_admin.pause_listing(request, Profile.objects.filter(pk=profile.pk))
    profile.refresh_from_db()
    assert profile.paused is True
    assert not Profile.objects.filter(pk=profile.pk).published().exists()
    profile_admin.resume_listing(request, Profile.objects.filter(pk=profile.pk))
    profile.refresh_from_db()
    assert profile.paused is False

    profile_admin.suspend_listing(request, Profile.objects.filter(pk=profile.pk))
    profile.refresh_from_db()
    assert profile.moderation_status == Profile.Moderation.RESTRICTED
    assert profile.paused is True
    assert not Profile.objects.filter(pk=profile.pk).published().exists()
    suspended = profile_admin.get_queryset(request).get(pk=profile.pk)
    suspended_menu = profile_admin.profile_summary(suspended)
    assert "tone-reactivate" in suspended_menu
    assert "tone-suspend" not in suspended_menu
    profile_admin.reactivate_listing(request, Profile.objects.filter(pk=profile.pk))
    profile.refresh_from_db()
    assert profile.moderation_status == Profile.Moderation.APPROVED
    assert profile.paused is False

    plan.audience = MembershipPlan.Audience.ORGANISATION
    plan.save(update_fields=["audience"])
    MembershipReceipt.objects.filter(pk=subscription.receipt.pk).update(term_days=30)
    agency = profile_admin.get_queryset(request).get(pk=profile.pk)
    assert agency.membership_ends is None and not agency.publicly_live
    assert "Agency" not in str(profile_admin.membership(agency))
    MembershipReceipt.objects.filter(pk=subscription.receipt.pk).update(term_days=15)
    plan.audience = MembershipPlan.Audience.INDIVIDUAL
    plan.save(update_fields=["audience"])
    fortnight = profile_admin.get_queryset(request).get(pk=profile.pk)
    assert "15 days" in str(profile_admin.membership(fortnight))
    MembershipReceipt.objects.filter(pk=subscription.receipt.pk).update(term_days=30)
    monthly = profile_admin.get_queryset(request).get(pk=profile.pk)
    assert "Monthly" in str(profile_admin.membership(monthly))


@pytest.mark.django_db
def test_development_membership_admin_can_grant_current_plan(eligible):
    operator = get_user_model().objects.create_user(
        "operator@example.test", is_staff=True, is_superuser=True
    )
    request = RequestFactory().post("/admin/")
    request.user = operator
    model_admin = admin.site._registry[Subscription]
    assert model_admin.has_add_permission(request)
    plan = MembershipPlan.objects.create(slug="local", name="Local plan")
    now = timezone.now()
    payload = {
        "owner": eligible["owner"].pk,
        "country": eligible["country"].pk,
        "plan": plan.pk,
        "status": Subscription.Status.ACTIVE,
        "starts_at": now,
        "ends_at": now + timedelta(days=7),
    }
    form = model_admin.form(data=payload)
    assert not form.is_valid()
    assert "plan" in form.errors
    MembershipRate.objects.create(
        plan=plan, country=eligible["country"], duration_days=7, amount=450
    )
    form = model_admin.form(data=payload)
    assert form.is_valid(), form.errors
    grant = form.save()
    assert grant.plan == plan
    assert "plan" in model_admin.get_readonly_fields(request, grant)
    request.user = eligible["owner"]
    assert not model_admin.has_add_permission(request)


@pytest.mark.django_db
def test_public_location_filters_and_report(eligible):
    client = APIClient(enforce_csrf_checks=True)
    profile = eligible["profile"]
    city = profile.city
    assert client.get("/api/v1/locations/").json()["cities"][0]["id"] == str(city.pk)
    assert (
        client.get(f"/api/v1/profiles/?city={city.pk}&country=KE").json()["count"] == 1
    )
    assert client.get("/api/v1/profiles/?city=invalid").status_code == 400
    public_data = client.get(f"/api/v1/profiles/{profile.pk}/").json()
    assert set(public_data) == {
        "id",
        "slug",
        "display_name",
        "introduction",
        "city",
        "area",
        "age",
        "gender",
        "directory_tier",
        "badge_tier",
        "languages",
        "interests",
        "availability",
        "orientation",
        "ethnicity",
        "nationality",
        "body_type",
        "bust_size",
        "additional_cities",
        "nearby_areas",
        "videos",
        "photos",
        "card_photo_id",
        "services",
        "meeting_preferences",
        "contact_phone",
        "has_video",
        "is_new",
        "contact_email",
        "viber_phone",
        "reviews",
    }
    url = f"/api/v1/profiles/{profile.pk}/report/"
    assert client.post(url, {"reason": "consent"}, format="json").status_code == 403
    csrf = client.get("/api/v1/auth/session/").json()["csrf_token"]
    headers = {"HTTP_X_CSRFTOKEN": csrf}
    assert (
        client.post(url, {"reason": "fake"}, format="json", **headers).status_code
        == 400
    )
    assert (
        client.post(url, {"reason": "consent"}, format="json", **headers).status_code
        == 201
    )
    assert ContentReport.objects.get().profile_id == profile.pk


@pytest.mark.django_db
def test_locations_seed_is_idempotent_and_preserves_availability():
    call_command("seed_locations")
    assert Country.objects.count() == 4
    deferred = Country.objects.create(code="RW", name="Rwanda", currency="RWF")
    old_region = Region.objects.create(country=deferred, name="Kigali")
    City.objects.create(region=old_region, name="Kigali", listed_in_directory=True)
    mombasa = City.objects.get(region__country_id="KE", name="Mombasa")
    Area.objects.get(city=mombasa, name="Bamburi")
    City.objects.create(region=mombasa.region, name="Additional town")
    client = APIClient()
    catalog = client.get("/api/v1/location-catalog/").json()
    assert {country["code"] for country in catalog["countries"]} == {
        "KE",
        "UG",
        "TZ",
        "ZA",
    }
    assert not any(country["enabled"] for country in catalog["countries"])
    assert not {"Kigali", "Additional town"} & {
        city["name"] for city in catalog["cities"]
    }
    assert {"Mombasa", "Kampala", "Dar es Salaam", "Cape Town"} <= {
        city["name"] for city in catalog["cities"]
    }
    assert any(
        area["name"] == "Bamburi" and area["city"] == str(mombasa.pk)
        for area in catalog["areas"]
    )
    assert client.get("/api/v1/locations/").json()["cities"] == []
    Country.objects.filter(code="KE").update(enabled=True)
    City.objects.filter(pk=mombasa.pk).update(listed_in_directory=False)
    call_command("seed_locations")
    assert Country.objects.get(code="KE").enabled
    assert not City.objects.get(pk=mombasa.pk).listed_in_directory
    assert (
        City.objects.count()
        == sum(len(towns) for regions in TOWNS.values() for towns in regions.values())
        + 2
    )


@pytest.mark.django_db
def test_readiness_and_request_identifier():
    client = APIClient()
    live = client.get("/health/live")
    ready = client.get("/health/ready")
    assert live.status_code == ready.status_code == 200
    assert live.json() == ready.json() == {"status": "ok"}
    assert live.headers["X-Request-ID"] != ready.headers["X-Request-ID"]


@override_settings(ROOT_URLCONF="config.owner_urls", ADMIN_EMAIL_DOMAINS={"example.test"})
def review_edit(profile, decision="approve", version=None):
    from django.conf import settings
    from django.test import Client
    from django.urls import reverse

    from config.staff_access import STAFF_SESSION

    clear_url_caches()
    staff, _ = get_user_model().objects.get_or_create(
        email="listing-editor@example.test", defaults={"is_staff": True, "is_superuser": True}
    )
    client = Client()
    client.force_login(staff)
    session = client.session
    session[STAFF_SESSION] = str(staff.pk)
    session.save()
    client.cookies[settings.OWNER_SESSION_COOKIE_NAME] = session.session_key
    del client.cookies[settings.SESSION_COOKIE_NAME]
    profile.refresh_from_db()
    url = reverse("admin:profile-review-edit", args=[profile.pk])
    sheet = client.get(reverse("admin:profiles_profile_change", args=[profile.pk]))
    assert url in sheet.content.decode()
    response = client.post(url, {
        "edit_decision": decision, "edit_version": version or profile.listing_edit["version"],
    })
    assert response.status_code == (409 if version else 302), response.content[:200]
    profile.refresh_from_db()
    if not version:
        assert (profile.listing_edit or {}).get("status") != "pending"


@pytest.mark.django_db
def test_neighbourhood_filter_and_draft_city_consistency(eligible):
    profile = eligible["profile"]
    city = profile.city
    area = Area.objects.create(city=city, name="Kilimani")
    other_city = City.objects.create(region_id=city.region_id, name="Another town")
    foreign_area = Area.objects.create(city=other_city, name="Another neighbourhood")
    profile.area = area
    profile.save(update_fields=["area"])
    client = APIClient()
    assert (
        client.get(
            f"/api/v1/profiles/?region={city.region_id}&area={area.pk}&q=fixture"
        ).json()["count"]
        == 1
    )
    assert client.get(f"/api/v1/profiles/?area={foreign_area.pk}").json()["count"] == 0
    assert (
        client.get("/api/v1/profiles/?region=99999999999999999999").status_code == 400
    )
    assert (
        client.get(f"/api/v1/profiles/{profile.pk}/").json()["area"]["name"]
        == "Kilimani"
    )

    client.force_login(eligible["owner"])
    url = "/api/v1/profile/me/"
    assert (
        client.put(url, {"area": str(foreign_area.pk)}, format="json").status_code
        == 400
    )
    response = client.put(url, {"city": str(other_city.pk)}, format="json")
    assert response.status_code == 200
    assert response.json()["area"] is None
    assert response.json()["city"] == str(other_city.pk)
    assert Profile.objects.published().get(pk=profile.pk).city_id == city.pk
    assert client.get(url).json()["city"] == str(other_city.pk)
    assert response.json()["moderation_status"] == "approved"
    assert response.json()["edit_status"] == "pending"
    review_edit(profile)
    assert Profile.objects.published().get(pk=profile.pk).city_id == other_city.pk


@pytest.mark.django_db
def test_neighbourhood_filter_includes_local_areas(eligible):
    profile = eligible["profile"]
    parent = Area.objects.create(city=profile.city, name="Neighbourhood")
    local = Area.objects.create(city=profile.city, name="Local Area", parent=parent)
    sibling = Area.objects.create(city=profile.city, name="Other Area", parent=parent)
    profile.area = local
    profile.save(update_fields=["area"])
    client = APIClient()

    for location in (parent, local):
        data = client.get("/api/v1/profiles/", {"area": location.pk}).json()
        assert data["count"] == 1
        assert data["results"][0]["area"]["parent"] == str(parent.pk)
    assert client.get("/api/v1/profiles/", {"area": sibling.pk}).json()["count"] == 0

    parent.approved = False
    parent.save(update_fields=["approved"])
    assert client.get("/api/v1/profiles/", {"area": parent.pk}).json()["count"] == 0
    assert client.get("/api/v1/profiles/", {"area": local.pk}).json()["count"] == 0
    listing = client.get("/api/v1/profiles/").json()["results"][0]
    assert listing["area"] is None
    catalog = client.get("/api/v1/location-catalog/").json()
    assert str(local.pk) not in {area["id"] for area in catalog["areas"]}
    parent.approved = True
    parent.save(update_fields=["approved"])
    assert client.get("/api/v1/profiles/", {"area": local.pk}).json()["count"] == 1

    with pytest.raises(ValidationError):
        Area(city=profile.city, parent=local, name="Third level").full_clean()
    other = City.objects.create(region=profile.city.region, name="Another town")
    with pytest.raises(ValidationError):
        Area(city=other, parent=parent, name="Different town").full_clean()


@pytest.mark.django_db
def test_age_search_requires_consent_and_verified_birth_date(eligible):
    profile = eligible["profile"]
    profile.gender = Profile.Gender.WOMAN
    profile.verified_birth_date = birthday_cutoff(timezone.localdate(), 35)
    profile.save()
    client = APIClient()
    endpoint = "/api/v1/profiles/"
    query = {"age_min": 35, "age_max": 35, "gender": "woman"}
    assert client.get(endpoint, query).json()["count"] == 0
    assert client.get(endpoint, {"gender": "woman"}).json()["results"][0]["age"] is None
    profile.show_age = True
    profile.save(update_fields=["show_age"])
    data = client.get(endpoint, query).json()
    assert data["count"] == 1
    assert data["results"][0]["age"] == 35
    assert "verified_birth_date" not in data["results"][0]
    assert client.get(endpoint, {**query, "gender": "man"}).json()["count"] == 0
    assert client.get(endpoint, {**query, "age_min": 36}).status_code == 400
    assert client.get(endpoint, {"age_min": 17}).status_code == 400
    assert client.get(endpoint, {"gender": "invalid"}).status_code == 400

    for gender in ("trans_woman", "trans_man", "non_binary"):
        profile.gender = gender
        profile.save(update_fields=["gender"])
        matches = client.get(endpoint, {"gender": gender}).json()
        assert matches["count"] == 1
        assert matches["results"][0]["gender"] == gender

    client.force_login(eligible["owner"])
    response = client.put(
        "/api/v1/profile/me/",
        {
            "gender": "trans_woman",
            "verified_birth_date": "2000-01-01",
        },
        format="json",
    )
    assert response.json()["moderation_status"] == "approved"
    assert response.json()["edit_status"] == "pending"
    review_edit(profile)
    profile.refresh_from_db()
    assert profile.verified_birth_date == birthday_cutoff(timezone.localdate(), 35)
    assert profile.gender == Profile.Gender.TRANS_WOMAN


@pytest.mark.django_db
def test_pricing_publication_and_owner_access():
    call_command("seed_locations")
    assert (
        Area.objects.get(city__name="Nairobi", name="Eastleigh North").parent.name
        == "Eastleigh"
    )
    assert (
        Area.objects.get(city__name="Mombasa", name="Kiembeni").parent.name == "Bamburi"
    )
    call_command("seed_membership_plans")
    call_command("seed_membership_plans")
    assert MembershipPlan.objects.count() == 4
    assert MembershipRate.objects.count() == 40
    assert MembershipPlan.objects.get(slug="vip").featured
    assert not MembershipPlan.objects.filter(slug="prime").exists()
    assert not MembershipPlan.objects.filter(slug="prime-vip").exists()
    retired = MembershipPlan.objects.create(
        slug="historical", name="Archived plan", published=True, archived=True
    )
    MembershipRate.objects.create(
        plan=retired, country_id="KE", duration_days=7, amount=1000, published=True
    )
    client = APIClient()
    assert client.get("/api/v1/pricing/").json() == []

    plan = MembershipPlan.objects.get(slug="regular")
    MembershipPlan.objects.filter(pk=plan.pk).update(
        summary="Standard directory listing."
    )
    kenya_rates = plan.rates.filter(country_id="KE")
    kenya_rates.filter(duration_days=7).update(amount=399)
    kenya_rates.filter(duration_days=15).update(amount=975)
    kenya_rates.filter(duration_days=30).update(amount=1800, published=True)
    vip = MembershipPlan.objects.get(slug="vip")
    MembershipPlan.objects.filter(pk=vip.pk).update(
        summary="Owner-written description."
    )
    call_command("seed_membership_plans", "--refresh-reference-drafts")
    assert dict(kenya_rates.values_list("duration_days", "amount")) == {
        7: 500,
        15: 975,
        30: 1800,
    }
    plan.refresh_from_db()
    vip.refresh_from_db()
    assert "your city or neighbourhood" in plan.summary
    assert vip.summary == "Owner-written description."
    assert dict(
        plan.rates.filter(duration_days=7).values_list("country_id", "amount")
    ) == {
        "KE": 500,
        "UG": 16500,
        "TZ": 10500,
        "ZA": 50,
    }
    uganda_rate = plan.rates.get(country_id="UG", duration_days=7)
    uganda_rate.published = True
    uganda_rate.save(update_fields=["published"])
    call_command("seed_membership_plans", "--ugx-per-kes", "35", "--tzs-per-kes", "22")
    uganda_rate.refresh_from_db()
    assert uganda_rate.amount == 16500
    assert plan.rates.get(country_id="TZ", duration_days=7).amount == 11000
    assert plan.rates.get(country_id="ZA", duration_days=7).amount == 50
    preview = PricingPreviewList.as_view()(
        RequestFactory().get("/internal/pricing-preview/")
    )
    assert preview["Cache-Control"] == "private, no-store"
    assert [item["slug"] for item in preview.data] == [
        "regular",
        "vip",
        "vvip",
        "agency-diamond",
    ]
    diamond = MembershipPlan.objects.get(slug="agency-diamond")
    assert list(diamond.rates.filter(country_id="KE").values_list(
        "duration_days", "amount", "published"
    )) == [(30, 9500, False)]

    plan.published = True
    plan.save(update_fields=["published"])
    kenya_rates.filter(duration_days=7).update(published=True)
    kenya_rates.filter(duration_days=30).update(published=False)
    assert client.get("/api/v1/pricing/").json() == []
    Country.objects.filter(code="KE").update(enabled=True)
    [published] = client.get("/api/v1/pricing/").json()
    assert published["slug"] == "regular"
    assert published["rates"] == [
        {
            "country": "KE",
            "country_name": "Kenya",
            "currency": "KES",
            "amount": "500.00",
            "duration_days": 7,
            "base_amount": "500.00",
            "offer": None,
        }
    ]

    request = RequestFactory().get("/admin/")
    request.user = get_user_model().objects.create_user(
        "staff@example.test", is_staff=True
    )
    assert not admin.site.has_permission(request)
    request.user.is_superuser = True
    assert not admin.site.has_permission(request)
    assert all(
        admin.site.is_registered(model)
        for model in (Country, City, Area, Profile, MembershipPlan, Subscription)
    )


@pytest.mark.django_db
def test_premium_directory_filters_require_eligible_active_tier(eligible):
    client = APIClient()
    membership = eligible["subscription"]
    vip = MembershipPlan.objects.create(slug="vip", name="VIP", directory_tier="vip")
    membership.plan = vip
    membership.save(update_fields=["plan"])
    url = "/api/v1/profiles/"
    vip_results = client.get(url, {"tier": "vip"}).json()
    assert vip_results["count"] == 1
    assert vip_results["results"][0]["directory_tier"] == "vip"
    assert vip_results["results"][0]["badge_tier"] == "vip"
    assert client.get(url, {"tier": "vvip"}).json()["count"] == 0
    assert client.get(url, {"tier": "unknown"}).status_code == 400
    eligible["profile"].paused = True
    eligible["profile"].save(update_fields=["paused"])
    assert client.get(url, {"tier": "vip"}).json()["count"] == 0


@pytest.mark.django_db
def test_public_badge_uses_selected_plan_for_an_owner_authorized_listing(eligible):
    client = APIClient()
    profile = eligible["profile"]
    subscription = eligible["subscription"]
    detail = f"/api/v1/profiles/{profile.pk}/"
    directory = "/api/v1/profiles/"
    onboarding = ListingOnboarding.objects.create(owner=eligible["owner"], country=eligible["country"])
    vvip = MembershipPlan.objects.create(slug="vvip", name="VVIP", directory_tier="vvip")
    regular = MembershipPlan.objects.create(slug="regular", name="Regular")
    vvip_rate = MembershipRate.objects.create(plan=vvip, country=eligible["country"], amount=1000, duration_days=7)
    regular_rate = MembershipRate.objects.create(plan=regular, country=eligible["country"], amount=500, duration_days=7)
    onboarding.rate = vvip_rate
    onboarding.save(update_fields=["rate"])

    assert client.get(detail).json()["badge_tier"] == ""
    subscription.status = Subscription.Status.EXPIRED
    subscription.save(update_fields=["status"])
    assert client.get(detail).status_code == 404
    Profile.objects.filter(pk=profile.pk).update(publication_payment_override=True)
    assert client.get(detail).json()["badge_tier"] == "vvip"
    card = client.get(directory).json()["results"][0]
    assert card["badge_tier"] == "vvip"
    assert card["directory_tier"] == ""
    assert client.get(directory, {"tier": "vvip"}).json()["count"] == 0

    onboarding.rate = regular_rate
    onboarding.save(update_fields=["rate"])
    assert client.get(detail).json()["badge_tier"] == ""
    subscription.plan = vvip
    subscription.status = Subscription.Status.ACTIVE
    subscription.save(update_fields=["plan", "status"])
    assert client.get(detail).json()["badge_tier"] == "vvip"


@pytest.mark.django_db
def test_automatic_introduction_respects_approval_and_owner_text(eligible):
    profile = eligible["profile"]
    profile.city.listed_in_directory = True
    profile.city.save(update_fields=["listed_in_directory"])
    eastleigh = Area.objects.create(city=profile.city, name="Eastleigh")
    komarock = Area.objects.create(city=profile.city, name="Komarock")
    template = IntroductionTemplate.objects.get()
    template.text = (
        "Meet {name} in {location}.{age_sentence}{services_sentence}{nearby_sentence}"
    )
    template.full_clean()
    template.save()
    approved = ListingService.objects.get(name="Dinner date")
    pending = ListingService.objects.create(
        name="Pending test service", submitted_by=eligible["owner"]
    )
    owner = APIClient()
    owner.force_login(eligible["owner"])
    draft = "/api/v1/profile/me/"
    detail = f"/api/v1/profiles/{profile.pk}/"
    saved = owner.put(
        draft,
        {
            "introduction": " ",
            "area": str(eastleigh.pk),
            "nearby_areas": [str(komarock.pk)],
            "declared_age": 29,
            "services": [str(approved.pk), str(pending.pk)],
            "meeting_preferences": ["incall"],
        },
        format="json",
    ).json()
    assert saved["edit_status"] == "pending"
    assert saved["introduction"] == ""
    assert APIClient().get(detail).json()["introduction"] == profile.introduction
    review_edit(profile)
    saved = owner.get(draft).json()
    assert (
        saved["generated_introduction"]
        == "Meet Fixture in Eastleigh, Nairobi. They offer Dinner date. They’re also available around Komarock."
    )
    IntroductionTemplate.objects.filter(pk=1).update(text="New template for {name}.")
    response = APIClient().get(detail).json()
    assert response["introduction"] == saved["generated_introduction"]
    approved.active = False
    approved.save(update_fields=["active"])
    assert APIClient().get(detail).json()["introduction"] == (
        "Meet Fixture in Eastleigh, Nairobi. They’re also available around Komarock."
    )
    written = owner.put(
        draft, {"introduction": "A personal introduction."}, format="json"
    ).json()
    assert written["introduction"] == "A personal introduction."
    assert written["generated_introduction"] == ""
    assert written["edit_status"] == "pending"
    template.text = "{owner.email}"
    with pytest.raises(ValidationError):
        template.full_clean()


@pytest.mark.django_db
def test_catalog_and_meeting_preferences_are_reviewed(eligible):
    public = APIClient()
    owner = APIClient(enforce_csrf_checks=True)
    owner.force_login(eligible["owner"])
    draft = "/api/v1/profile/me/"
    endpoint = "/api/v1/listing-services/"
    assert public.get(endpoint).status_code == 403
    assert (
        owner.post(
            endpoint, {"name": "Sample Catalog Entry"}, format="json"
        ).status_code
        == 403
    )
    token = owner.get("/api/v1/auth/session/").json()["csrf_token"]
    headers = {"HTTP_X_CSRFTOKEN": token}
    created = owner.post(
        endpoint, {"name": "Sample Catalog Entry"}, format="json", **headers
    )
    assert created.status_code == 201
    pending = created.json()
    assert not pending["active"]
    assert (
        owner.post(
            endpoint, {"name": "sample catalog entry"}, format="json", **headers
        ).json()
        == pending
    )
    other = APIClient()
    other.force_login(
        get_user_model().objects.create_user("catalog-other@example.test")
    )
    assert pending not in other.get(endpoint).json()
    assert (
        other.put(draft, {"services": [pending["id"]]}, format="json").status_code
        == 400
    )
    names = [item["name"].lower() for item in owner.get(endpoint).json()]
    assert names == sorted(names)
    assert (
        owner.put(
            draft, {"meeting_preferences": ["somewhere"]}, format="json", **headers
        ).status_code
        == 400
    )
    updated = owner.put(
        draft,
        {"services": [pending["id"]], "meeting_preferences": ["outcall", "incall"]},
        format="json",
        **headers,
    )
    assert updated.status_code == 200
    assert updated.json()["meeting_preferences"] == ["incall", "outcall"]
    assert updated.json()["edit_status"] == "pending"
    profile = eligible["profile"]
    detail = f"/api/v1/profiles/{profile.pk}/"
    assert public.get(detail).status_code == 200
    review_edit(profile)
    assert public.get(detail).json()["services"] == []
    ListingService.objects.filter(pk=pending["id"]).update(active=True)
    assert public.get(detail).json()["services"] == [pending["name"]]
    assert public.get(detail).json()["meeting_preferences"] == ["incall", "outcall"]


@pytest.mark.django_db
def test_profile_reviews_are_private_until_moderated(eligible):
    profile = eligible["profile"]
    detail = f"/api/v1/profiles/{profile.pk}/"
    endpoint = f"{detail}reviews/"
    client = APIClient(enforce_csrf_checks=True)
    payload = {"rating": 4, "comment": "A firsthand review.", "met_in_person": True}
    assert client.post(endpoint, payload, format="json").status_code == 403
    csrf = client.get("/api/v1/auth/session/").json()["csrf_token"]
    headers = {"HTTP_X_CSRFTOKEN": csrf}

    owner = APIClient()
    owner.force_login(eligible["owner"])
    assert owner.post(endpoint, payload, format="json").status_code == 403
    for invalid in ({"rating": 6}, {"met_in_person": False}, {"comment": " "}):
        assert client.post(endpoint, {**payload, **invalid}, format="json", **headers).status_code == 400
    assert client.post(endpoint, payload, format="json", **headers).status_code == 201
    assert client.post(endpoint, payload, format="json", **headers).status_code == 409

    public = APIClient()
    assert public.get(detail).json()["reviews"] == {"count": 0, "average": None, "recent": []}
    review = ProfileReview.objects.get(profile=profile)
    assert review.author_id is None
    assert review.status == ProfileReview.Status.PENDING
    review.status = ProfileReview.Status.APPROVED
    review.save(update_fields=["status"])
    summary = public.get(detail).json()["reviews"]
    assert summary["count"] == 1 and summary["average"] == 4
    assert set(summary["recent"][0]) == {"id", "rating", "comment", "created_at"}
    assert summary["recent"][0]["comment"] == payload["comment"]
    review.status = ProfileReview.Status.REJECTED
    review.save(update_fields=["status"])
    assert public.get(detail).json()["reviews"]["count"] == 0
    profile.paused = True
    profile.save(update_fields=["paused"])
    assert client.post(endpoint, payload, format="json", **headers).status_code == 404


@pytest.mark.django_db
def test_public_contact_channels_require_owner_opt_in_and_review(eligible):
    profile = eligible["profile"]
    owner = eligible["owner"]
    client = APIClient()
    client.force_login(owner)
    public = APIClient()
    draft = "/api/v1/profile/me/"
    detail = f"/api/v1/profiles/{profile.pk}/"

    initial = public.get(detail).json()
    assert not initial["contact_email"]
    assert initial["viber_phone"] is None
    assert owner.email not in public.get(detail).content.decode()
    assert client.put(draft, {"share_viber": True}, format="json").status_code == 400
    assert (
        client.put(draft, {"contact_email": "not-an-email"}, format="json").status_code
        == 400
    )
    email = "listing-contact@example.com"
    phone = "+254700000000"
    saved = client.put(
        draft,
        {
            "contact_email": email,
            "contact_phone": phone,
            "share_contact": True,
            "share_viber": True,
        },
        format="json",
    )
    assert saved.status_code == 200
    assert saved.json()["edit_status"] == "pending"
    assert public.get(detail).json()["contact_email"] != email
    review_edit(profile)
    published = public.get(detail).json()
    assert published["contact_email"] == email
    assert published["viber_phone"] == phone
    card = public.get("/api/v1/profiles/").json()["results"][0]
    assert "contact_email" not in card and "viber_phone" not in card
    assert card["contact_phone"] == phone

    saved = client.put(draft, {"contact_phone": "+254711000000"}, format="json")
    assert saved.status_code == 200
    assert saved.json()["share_viber"] is False
    assert saved.json()["share_contact"] is False
    saved = client.put(draft, {"contact_email": ""}, format="json")
    assert saved.status_code == 200
    Profile.objects.filter(pk=profile.pk).update(moderation_status=Profile.Moderation.APPROVED)
    published = public.get(detail).json()
    assert not published["contact_email"]
    assert published["viber_phone"] is None
    assert public.get("/api/v1/profiles/").json()["results"][0]["contact_phone"] is None


@pytest.mark.django_db
def test_profile_details_have_distinct_privacy_review_and_location_rules(eligible):
    profile = eligible["profile"]
    client = APIClient()
    client.force_login(eligible["owner"])
    public = APIClient()
    draft = "/api/v1/profile/me/"
    detail = f"/api/v1/profiles/{profile.pk}/"
    profile.city.listed_in_directory = True
    profile.city.save(update_fields=["listed_in_directory"])
    town = City.objects.create(
        region=profile.city.region, name="Thika", listed_in_directory=True
    )
    area = Area.objects.create(city=profile.city, name="Westlands")
    assert (
        client.put(draft, {"contact_phone": "+255712345678"}, format="json").status_code
        == 400
    )
    too_many = [
        Area.objects.create(city=profile.city, name=f"Neighbourhood {number}").pk
        for number in range(4)
    ]
    assert (
        client.put(
            draft, {"nearby_areas": [str(pk) for pk in too_many]}, format="json"
        ).status_code
        == 400
    )
    assert client.put(draft, {"declared_age": 17}, format="json").status_code == 400
    assert (
        client.put(
            draft, {"additional_cities": [str(profile.city.pk)]}, format="json"
        ).status_code
        == 400
    )
    saved = client.put(
        draft,
        {
            "contact_phone": "+254 700 000 000",
            "declared_age": 30,
            "orientation": "Bisexual",
            "ethnicity": "Example",
            "nationality": "Kenyan",
            "body_type": "Athletic",
            "bust_size": "Medium",
            "languages": [{"name": "English", "level": "fluent"}],
            "interests": ["Photography"],
            "availability": ["weekends"],
            "nearby_areas": [str(area.pk)],
            "additional_cities": [str(town.pk)],
        },
        format="json",
    )
    assert saved.status_code == 200
    assert saved.json()["edit_status"] == "pending"
    assert saved.json()["declared_age"] == 30
    assert public.get(detail).status_code == 200
    review_edit(profile)
    data = public.get(detail).json()
    assert data["languages"] == [{"name": "English", "level": "fluent"}]
    assert data["interests"] == ["Photography"]
    assert data["additional_cities"] == ["Thika"]
    assert data["nearby_areas"] == ["Westlands"]
    assert data["orientation"] == data["ethnicity"] == ""
    assert data["nationality"] == data["body_type"] == data["bust_size"] == ""
    assert "share_appearance" not in data
    assert data["age"] is None
    assert data["contact_phone"] is None and "declared_age" not in data
    assert (
        client.put(draft, {"share_contact": True}, format="json").json()[
            "edit_status"
        ]
        == "pending"
    )
    assert public.get(detail).status_code == 200
    review_edit(profile)
    assert public.get(detail).json()["contact_phone"] == "+254700000000"
    assert public.get("/api/v1/profiles/", {"city": town.pk}).json()["count"] == 1
    assert public.get("/api/v1/profiles/", {"area": area.pk}).json()["count"] == 1
    assert (
        client.put(draft, {"share_demographics": True}, format="json").json()[
            "edit_status"
        ]
        == "pending"
    )
    review_edit(profile)
    assert public.get(detail).json()["orientation"] == "Bisexual"
    saved = client.put(draft, {"share_appearance": True}, format="json")
    assert saved.json()["edit_status"] == "pending"
    assert public.get(detail).status_code == 200
    review_edit(profile)
    data = public.get(detail).json()
    assert (data["nationality"], data["body_type"], data["bust_size"]) == (
        "Kenyan",
        "Athletic",
        "Medium",
    )


@pytest.mark.django_db
def test_profile_photo_needs_approval_and_eligible_profile(
    eligible, settings, monkeypatch, tmp_path
):
    settings.PRIVATE_MEDIA_ROOT = str(tmp_path)
    settings.APP_ENV = "production"
    settings.DEBUG = False
    profile = eligible["profile"]
    owner = APIClient(enforce_csrf_checks=True)
    owner.force_login(eligible["owner"])
    csrf = owner.get("/api/v1/auth/session/").json()["csrf_token"]
    endpoint = "/api/v1/profile/me/photos/"
    Profile.objects.filter(pk=profile.pk).update(
        age_verified_at=None, identity_verified_at=None
    )
    data = b"RIFF\x00\x00\x00\x00WEBPfixture"
    monkeypatch.setattr("apps.profiles.photos.clean_photo", lambda raw, square: raw)

    def form():
        return {
            "kind": "main",
            "consent": "true",
            "photo": SimpleUploadedFile("photo.jpg", data),
        }

    assert owner.post(endpoint, form(), format="multipart").status_code == 403
    policy, _ = PlatformSettings.objects.update_or_create(pk=1, defaults={"individual_photos": False, "agency_photos": True})
    assert owner.post(endpoint, form(), format="multipart", HTTP_X_CSRFTOKEN=csrf).status_code == 403
    policy.individual_photos = True
    policy.save()
    draft = owner.get("/api/v1/profile/me/").json()
    assert draft["photo_uploads_enabled"] and not draft["video_uploads_enabled"]
    created = owner.post(endpoint, form(), format="multipart", HTTP_X_CSRFTOKEN=csrf)
    assert created.status_code == 201
    photo = created.json()
    assert photo["status"] == "pending"
    assert (
        owner.post(
            endpoint, form(), format="multipart", HTTP_X_CSRFTOKEN=csrf
        ).status_code
        == 400
    )
    public = APIClient()
    file_url = f"/api/v1/photos/{photo['id']}/file/"
    owner_url = f"{endpoint}{photo['id']}/"
    detail = f"/api/v1/profiles/{profile.pk}/"
    assert public.get(file_url).status_code == 404
    assert public.get(detail).status_code == 404
    assert owner.get(owner_url).content == data
    assert owner.get(owner_url)["Content-Type"] == "image/webp"
    draft = owner.get("/api/v1/profile/me/").json()
    assert draft["card_photo_id"] == photo["id"]
    assert draft["main_photo_status"] == "pending" and not draft["published"]
    ProfilePhoto.objects.filter(pk=photo["id"]).update(
        status=ProfileVideo.Status.APPROVED
    )
    assert public.get(detail).status_code == public.get(file_url).status_code == 404
    Profile.objects.filter(pk=profile.pk).update(age_verified_at=timezone.now(), identity_verified_at=timezone.now())
    assert public.get(detail).json()["photos"] == [{"id": photo["id"], "kind": "main"}]
    assert public.get(detail).json()["card_photo_id"] == photo["id"]
    response = public.get(file_url)
    assert response.content == data and "no-store" in response["Cache-Control"]
    Profile.objects.filter(pk=profile.pk).update(paused=True)
    assert public.get(file_url).status_code == 404
    assert owner.get(owner_url).content == data
    assert "no-store" in owner.get(owner_url)["Cache-Control"]
    assert public.get(owner_url).status_code == 403
    public.force_login(get_user_model().objects.create_user("other-photo@example.test"))
    assert public.get(owner_url).status_code == 404


@pytest.mark.django_db
def test_video_upload_review_and_publication(eligible, settings, monkeypatch, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = str(tmp_path)
    settings.APP_ENV = "production"
    settings.DEBUG = False
    public = APIClient()
    owner = APIClient(enforce_csrf_checks=True)
    owner.force_login(eligible["owner"])
    url = "/api/v1/profile/me/videos/"
    public_url = "/api/v1/videos/"
    data = b"\x00\x00\x00\x0cftypisom"

    def form(consent=True):
        return {
            "title": "Introduction",
            "consent": str(consent).lower(),
            "video": SimpleUploadedFile("test.mp4", data, content_type="video/mp4"),
        }

    assert owner.post(url, form(), format="multipart").status_code == 403
    csrf = owner.get("/api/v1/auth/session/").json()["csrf_token"]
    headers = {"HTTP_X_CSRFTOKEN": csrf}
    policy, _ = PlatformSettings.objects.update_or_create(pk=1, defaults={"individual_videos": False, "agency_videos": True})
    assert owner.post(url, form(), format="multipart", **headers).status_code == 403
    policy.individual_videos = True
    policy.save()
    Profile.objects.filter(pk=eligible["profile"].pk).update(age_verified_at=timezone.now() - timedelta(days=366))
    assert owner.post(url, form(), format="multipart", **headers).status_code == 403
    Profile.objects.filter(pk=eligible["profile"].pk).update(age_verified_at=timezone.now())
    draft = owner.get("/api/v1/profile/me/").json()
    assert draft["video_uploads_enabled"] and not draft["photo_uploads_enabled"]
    assert owner.post(url, form(), format="multipart", **headers).status_code == 400
    monkeypatch.setattr("apps.profiles.videos.validate_video", lambda raw: raw)
    profile = eligible["profile"]
    Profile.objects.filter(pk=profile.pk).update(moderation_status=Profile.Moderation.RESTRICTED)
    assert owner.post(url, form(), format="multipart", **headers).status_code == 403
    Profile.objects.filter(pk=profile.pk).update(moderation_status=profile.moderation_status)
    assert (
        owner.post(url, form(False), format="multipart", **headers).status_code == 400
    )
    created = owner.post(url, form(), format="multipart", **headers)
    assert created.status_code == 201
    video_id = created.json()["id"]
    policy.individual_videos = False
    policy.save()
    assert owner.post(url, form(), format="multipart", **headers).status_code == 403
    assert owner.get(url).json()[0]["id"] == video_id
    file_url = f"{public_url}{video_id}/file/"
    public_cards = "/api/v1/profiles/"
    assert created.json()["status"] == "pending"
    assert public.get(public_url).json()["count"] == 0
    assert public.get(file_url).status_code == 404
    assert public.get(public_cards).json()["results"][0]["has_video"] is False

    other = APIClient()
    other.force_login(
        get_user_model().objects.create_user("another-video-owner@example.test")
    )
    assert other.get(url).json() == []
    assert other.delete(f"{url}{video_id}/").status_code == 404
    ProfileVideo.objects.filter(pk=video_id).update(status=ProfileVideo.Status.APPROVED)
    assert public.get(public_url).json()["count"] == 1
    assert public.get(public_cards).json()["results"][0]["has_video"] is True
    assert public.get(public_url, {"search": "absent"}).json()["count"] == 0
    assert public.get(public_url, {"search": "Nairobi"}).json()["results"][0]["poster_id"] is None
    poster = ProfilePhoto.objects.create(
        profile=profile, kind="main", data=b"test", consented_at=timezone.now()
    )
    assert public.get(public_url, {"search": "Fixture"}).json()["count"] == 0
    ProfilePhoto.objects.filter(pk=poster.pk).update(status=ProfileVideo.Status.APPROVED)
    hit = public.get(public_url, {"search": "Intro"}).json()["results"][0]
    assert hit["poster_id"] == str(poster.pk)
    assert "data" not in hit and "contact_phone" not in hit
    Profile.objects.filter(pk=profile.pk).update(share_contact=True, contact_phone="+254700000000")
    assert public.get(public_url).json()["results"][0]["whatsapp"] == "https://wa.me/254700000000"
    Profile.objects.filter(pk=profile.pk).update(share_contact=False)
    assert public.get(public_url).json()["results"][0]["whatsapp"] is None
    response = public.get(file_url, HTTP_RANGE="bytes=0-3")
    assert response.status_code == 206
    assert response.content == data[:4]
    assert "no-store" in response["Cache-Control"]
    assert public.get(file_url, HTTP_RANGE="bytes=99-100").status_code == 416

    ProfileVideo.objects.filter(pk=video_id).update(status=ProfileVideo.Status.REJECTED)
    assert public.get(public_cards).json()["results"][0]["has_video"] is False

    eligible["profile"].paused = True
    eligible["profile"].save(update_fields=["paused"])
    assert public.get(public_url).json()["count"] == 0
    assert public.get(file_url).status_code == 404
    assert owner.delete(f"{url}{video_id}/", **headers).status_code == 204
    assert owner.get(url).json() == []


@pytest.mark.django_db
def test_homepage_lists_every_published_agency_without_per_agency_queries(eligible, django_assert_max_num_queries):
    city = eligible["profile"].city
    country = eligible["country"]
    country.listed_in_directory = city.listed_in_directory = True
    country.save(update_fields=["listed_in_directory"])
    city.save(update_fields=["listed_in_directory"])
    now = timezone.now()
    plan = MembershipPlan.objects.create(slug="diamond-feed", name="Diamond", audience="organisation")
    for i in range(16):
        owner = get_user_model().objects.create_user(
            email=f"feed-{i}@example.test", email_verified_at=now, adult_policy_acknowledged_at=now,
        )
        MassageAgency.objects.create(
            city=city, owner=owner, name=f"Agency {i}", publication_consent=i != 14, approved=i != 15,
        )
        Subscription.objects.create(
            owner=owner, country=country, plan=plan, status="active",
            starts_at=now - timedelta(days=2), ends_at=now + timedelta(days=1 if i != 13 else -1),
        )
    with django_assert_max_num_queries(6):
        cards = APIClient().get("/api/v1/massage-agencies/featured/").json()
    assert {row["name"] for row in cards} == {f"Agency {i}" for i in range(13)}
    assert all(not row["contact"] and not row["roster_count"] for row in cards)


@pytest.mark.django_db
def test_agencies_need_approval_consent_and_an_open_catalog_location(eligible):
    city = eligible["profile"].city
    country = eligible["country"]
    country.listed_in_directory = True
    country.save(update_fields=["listed_in_directory"])
    city.listed_in_directory = True
    city.save(update_fields=["listed_in_directory"])
    agency = MassageAgency.objects.create(
        city=city, name="Review fixture", publication_consent=True
    )
    client = APIClient()
    url = "/api/v1/massage-agencies/"
    assert client.get(url).json()["count"] == 0
    agency.approved = True
    agency.save(update_fields=["approved"])
    assert client.get(url).json()["count"] == 0
    agency.owner = eligible["owner"]
    agency.save(update_fields=["owner"])
    assert client.get(url).json()["count"] == 0
    term = eligible["subscription"]
    term.plan = MembershipPlan.objects.create(slug="diamond-test", name="Diamond", audience="organisation")
    term.save(update_fields=["plan"])
    assert not Profile.objects.published().exists()
    result = client.get(url).json()
    assert result["count"] == 1
    assert result["results"][0]["city"]["id"] == str(city.id)
    assert "publication_consent" not in result["results"][0]
    assert client.get(url, {"search": "Nairobi"}).json()["count"] == 1
    assert client.get(url, {"search": "absent"}).json()["count"] == 0
    agency.publication_consent = False
    agency.save(update_fields=["publication_consent"])
    assert client.get(url, {"search": "Review"}).json()["count"] == 0
    assert client.get(url).json()["count"] == 0
    agency.publication_consent = True
    agency.save(update_fields=["publication_consent"])
    country.enabled = False
    country.save(update_fields=["enabled"])
    assert client.get(url).json()["count"] == 0


@pytest.mark.django_db
def test_featured_profiles_paginate_and_use_public_eligibility(eligible):
    client = APIClient()
    endpoint = "/api/v1/profiles/featured/"
    assert client.get(endpoint, {"tier": "all", "q": "no-such-listing-796"}).json()["count"] == 0
    assert client.get(endpoint).json()["count"] == 0

    premium = MembershipPlan.objects.create(
        slug="featured-vip", name="VIP", directory_tier="vip"
    )
    top = MembershipPlan.objects.create(
        slug="featured-vvip", name="VVIP", directory_tier="vvip"
    )
    existing = eligible["profile"]
    membership = eligible["subscription"]
    standard = membership.plan
    membership.plan = top
    membership.save(update_fields=["plan"])
    now = timezone.now()
    user_model = get_user_model()
    users = user_model.objects.bulk_create(
        [
            user_model(
                email=f"featured-{index}@example.test",
                email_verified_at=now,
                adult_policy_acknowledged_at=now,
            )
            for index in range(103)
        ]
    )
    Profile.objects.bulk_create(
        [
            Profile(
                owner=owner,
                city=existing.city,
                display_name=f"Featured fixture {index}",
                age_verified_at=now,
                identity_verified_at=now,
                publication_consent=True,
                paused=index == 100,
                moderation_status=Profile.Moderation.APPROVED,
            )
            for index, owner in enumerate(users)
        ]
    )
    Subscription.objects.bulk_create(
        [
            Subscription(
                owner=owner,
                country=eligible["country"],
                plan=standard if index == 102 else premium,
                status=Subscription.Status.ACTIVE,
                starts_at=now - timedelta(days=2),
                ends_at=now - timedelta(days=1)
                if index == 101
                else now + timedelta(days=1),
            )
            for index, owner in enumerate([*users, existing.owner])
        ]
    )

    first = client.get(endpoint).json()
    second = client.get(endpoint, {"page": 2}).json()
    assert first["count"] == second["count"] == 101
    assert len(first["results"]) == 100
    assert first["results"][0]["id"] == str(existing.id)
    assert first["results"][0]["directory_tier"] == "vvip"
    assert all(item["directory_tier"] == "vip" for item in first["results"][1:])
    assert first["previous"] is None
    assert first["next"].endswith("?page=2")
    assert second["previous"] is not None and second["next"] is None
    assert len(second["results"]) == 1
    assert second["results"][0]["id"] not in {item["id"] for item in first["results"]}
    assert client.get(endpoint, {"page": 3}).status_code == 404

    options = {"tier": "all", "shuffle": 42}
    shuffled = client.get(endpoint, options).json()
    shuffled_next = client.get(endpoint, {**options, "page": 2}).json()
    assert shuffled["count"] == shuffled_next["count"] == 102
    assert shuffled["results"][0]["id"] == str(existing.id)
    assert all(item["directory_tier"] == "vip" for item in shuffled["results"][1:])
    assert [item["directory_tier"] for item in shuffled_next["results"]] == ["vip", ""]
    assert not {item["id"] for item in shuffled["results"]}.intersection(
        item["id"] for item in shuffled_next["results"]
    )
    assert client.get(endpoint, options).json()["results"] == shuffled["results"]
    assert (
        client.get(endpoint, {**options, "shuffle": 43}).json()["results"]
        != shuffled["results"]
    )
    assert client.get(endpoint, {"tier": "vvip"}).json()["count"] == 1
    vip = client.get(endpoint, {"tier": "vip"}).json()
    assert vip["count"] == 100
    assert str(existing.id) not in {item["id"] for item in vip["results"]}
    assert client.get(endpoint, {"shuffle": 0}).status_code == 400
    assert client.get(endpoint, {"tier": "standard"}).status_code == 400


@pytest.mark.django_db
def test_owner_media_removal_updates_console_inspector(eligible, settings):
    settings.DEBUG = True
    clear_url_caches()
    profile = eligible["profile"]
    now = timezone.now()
    photo = ProfilePhoto.objects.create(
        profile=profile, kind="main", consented_at=now, data=b"fixture"
    )
    clip = ProfileVideo.objects.create(
        profile=profile, title="Sample clip", consented_at=now, data=b"fixture"
    )
    model_admin = admin.site._registry[Profile]
    request = RequestFactory().get("/admin/profiles/profile/")

    @override_settings(ROOT_URLCONF="config.owner_urls")
    def inspector():
        return model_admin.profile_summary(
            model_admin.get_queryset(request).get(pk=profile.pk)
        )

    assert str(photo.pk) in inspector()
    assert str(clip.pk) in inspector()
    client = APIClient()
    client.force_authenticate(profile.owner)
    assert client.delete(f"/api/v1/profile/me/photos/{photo.pk}/").status_code == 204
    assert str(photo.pk) not in inspector()
    assert str(clip.pk) in inspector()
    assert client.delete("/api/v1/profile/me/").status_code == 204
    assert ProfileVideo.objects.filter(pk=clip.pk).exists()
    assert not Profile.objects.available().filter(pk=profile.pk).exists()
    assert client.get("/api/v1/profile/me/videos/").json() == []


@pytest.mark.django_db
def test_agency_onboarding_roster_and_paid_capacity(eligible):
    now = timezone.now()
    escort = eligible["profile"]
    country = eligible["country"]
    city = escort.city
    country.listed_in_directory = True
    country.save(update_fields=["listed_in_directory"])
    city.listed_in_directory = True
    city.save(update_fields=["listed_in_directory"])
    users = get_user_model().objects
    agency_owner = users.create_user(
        email="studio-owner@example.test",
        email_verified_at=now,
        adult_policy_acknowledged_at=now,
    )
    member = APIClient()
    member.force_login(agency_owner)
    public = APIClient()
    onboarding_path = "/api/v1/auth/onboarding/"
    workspace = "/api/v1/agency-workspace/"
    draft = {
        "kind": "organisation",
        "country": country.pk,
        "agency_city": city.pk,
        "agency_name": "Studio fixture",
        "agency_contact_phone": "0712345678",
        "agency_description": "Original studio information.",
    }
    assert (
        member.put(
            onboarding_path, {**draft, "submit_agency": True}, format="json"
        ).status_code
        == 400
    )
    assert not MassageAgency.objects.filter(owner=agency_owner).exists()
    plan = MembershipPlan.objects.create(
        slug="agency-diamond", name="Agency Diamond", audience="organisation", published=True
    )
    for days in (7, 15, 30):
        plan.rates.create(country=country, amount=9500, duration_days=days, published=True)
    [diamond] = public.get("/api/v1/pricing/").json()
    assert [(rate["duration_days"], rate["amount"]) for rate in diamond["rates"]] == [(30, "9500.00")]
    selection = {"plan": plan.slug, "country": country.pk, "days": 30}
    submit = {"agency_consent": True, "submit_agency": True}
    assert member.put(onboarding_path, {**draft, **submit}, format="json").status_code == 400
    assert member.put(onboarding_path, {
        **draft, **submit, "selection": {**selection, "days": 7}
    }, format="json").status_code == 400
    saved = member.put(onboarding_path, {**draft, "step": 4, "selection": selection}, format="json")
    assert saved.json()["selected_plan"] == selection
    assert not MassageAgency.objects.filter(owner=agency_owner).exists()
    assert member.put(onboarding_path, {"submit_agency": True}, format="json").status_code == 400
    plan.rates.filter(duration_days=30).update(published=False)
    assert member.put(onboarding_path, submit, format="json").status_code == 400
    plan.rates.filter(duration_days=30).update(published=True)
    assert (
        member.put(
            onboarding_path,
            {**draft, "agency_consent": True, "submit_agency": True},
            format="json",
        ).status_code
        == 200
    )
    agency = MassageAgency.objects.get(owner=agency_owner)
    path = f"/api/v1/massage-agencies/{agency.pk}/"
    assert agency.publication_consent and not agency.approved
    assert public.get(path).status_code == 404
    agency.approved = True
    agency.save(update_fields=["approved"])
    assert public.get(path).status_code == 404
    term = Subscription.objects.create(
        owner=agency_owner,
        country=country,
        plan=plan,
        status="active",
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=20),
    )
    assert public.get(path).json()["roster"] == []
    assert (
        member.post(
            workspace, {"action": "invite", "profile_id": escort.pk}, format="json"
        ).status_code
        == 200
    )
    entry = agency.roster.get(profile=escort)
    assert public.get(path).json()["roster"] == []
    assert (
        member.post(
            workspace, {"action": "join", "entry_id": entry.pk}, format="json"
        ).status_code
        == 400
    )
    individual = APIClient()
    individual.force_login(eligible["owner"])
    assert (
        individual.post(
            workspace, {"action": "join", "entry_id": entry.pk}, format="json"
        ).status_code
        == 200
    )
    assert [row["id"] for row in public.get(path).json()["roster"]] == [str(escort.pk)]
    clip = ProfileVideo.objects.create(profile=escort, title="Example", consented_at=now, data=b"fixture")
    assert public.get(path).json()["roster"][0]["videos"] == []
    clip.status = ProfileVideo.Status.APPROVED
    clip.save(update_fields=["status"])
    assert public.get(path).json()["roster"][0]["videos"] == [str(clip.pk)]
    assert "videos" not in public.get("/api/v1/massage-agencies/featured/").json()[0]["roster"][0]
    clip.status = ProfileVideo.Status.REJECTED
    clip.save(update_fields=["status"])
    assert public.get(path).json()["roster"][0]["videos"] == []
    assert (
        public.get("/api/v1/massage-agencies/featured/").json()[0]["roster_count"] == 1
    )

    for index in range(9):
        other = users.create_user(email=f"agency-slot-{index}@example.test")
        profile = Profile.objects.create(
            owner=other, city=city, display_name=f"Fixture {index}"
        )
        agency.roster.create(profile=profile)
    additional_owner = users.create_user(
        email="additional-escort@example.test",
        email_verified_at=now,
        adult_policy_acknowledged_at=now,
    )
    additional = Profile.objects.create(
        owner=additional_owner, age_verified_at=now, identity_verified_at=now,
        city=city,
        display_name="Additional fixture",
        moderation_status="approved",
        publication_consent=True,
        paused=False,
        publication_payment_override=True,
    )
    invite = {"action": "invite", "profile_id": additional.pk}
    assert member.post(workspace, invite, format="json").status_code == 400

    proposed = member.post(
        workspace, {"action": "request", "requested_limit": 12}, format="json"
    )
    assert proposed.status_code == 200
    pk = proposed.json()["agency"]["capacity"]["id"]
    assert (
        member.post(
            workspace, {"action": "request", "requested_limit": 13}, format="json"
        ).status_code
        == 400
    )
    change_capacity(
        agency.pk, "quote", {"request_id": pk, "amount": Decimal("2000.00")}
    )
    assert roster_limit(agency) == 10
    assert (
        member.post(
            workspace, {"action": "accept", "request_id": pk}, format="json"
        ).status_code
        == 200
    )
    assert member.post(workspace, invite, format="json").status_code == 400
    from rest_framework.exceptions import ValidationError as ApiValidationError

    with pytest.raises(ApiValidationError):
        change_capacity(
            agency.pk,
            "confirm",
            {
                "request_id": pk,
                "amount": Decimal("20.00"),
                "currency": "KES",
                "reference": "CAPACITY-FIXTURE",
            },
        )
    change_capacity(
        agency.pk,
        "confirm",
        {
            "request_id": pk,
            "amount": Decimal("2000.00"),
            "currency": "KES",
            "reference": "CAPACITY-FIXTURE",
        },
    )
    assert roster_limit(agency) == 12
    assert member.post(workspace, invite, format="json").status_code == 200
    term.status = "expired"
    term.save(update_fields=["status"])
    assert roster_limit(agency) == 10
    assert public.get(path).status_code == 404

    assert (
        member.put(
            onboarding_path, {"agency_description": "Revised text."}, format="json"
        ).status_code
        == 200
    )
    agency.refresh_from_db()
    assert agency.publication_consent and not agency.approved
    assert (
        member.put(
            onboarding_path, {"agency_consent": False}, format="json"
        ).status_code
        == 200
    )
    agency.refresh_from_db()
    assert not agency.publication_consent


@pytest.mark.django_db
def test_city_covers_follow_public_tier_order_and_stay_local(eligible):
    client = APIClient()
    city = eligible["profile"].city
    Country.objects.filter(pk=eligible["country"].pk).update(listed_in_directory=True)
    City.objects.filter(pk=city.pk).update(listed_in_directory=True)
    other = City.objects.create(region=city.region, name="Another town", listed_in_directory=True)
    now = timezone.now()

    def photo(profile):
        return ProfilePhoto.objects.create(
            profile=profile, kind=ProfilePhoto.Kind.MAIN, status=ProfileVideo.Status.APPROVED,
            consented_at=now, data=b"fixture",
        )

    def member(tier):
        owner = get_user_model().objects.create_user(
            email=f"{tier}@example.test", email_verified_at=now, adult_policy_acknowledged_at=now,
        )
        profile = Profile.objects.create(
            owner=owner, city=city, display_name=tier, publication_consent=True, paused=False,
            age_verified_at=now, identity_verified_at=now, moderation_status=Profile.Moderation.APPROVED,
        )
        Subscription.objects.create(
            owner=owner, plan=MembershipPlan.objects.create(slug=tier, name=tier, directory_tier=tier),
            country=eligible["country"], status=Subscription.Status.ACTIVE,
            starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=1),
        )
        return photo(profile)

    def cover():
        cities = client.get("/api/v1/location-catalog/?covers=1").json()["cities"]
        covers = {row["id"]: row["cover_photo_id"] for row in cities}
        assert covers[str(other.pk)] is None
        return covers[str(city.pk)]

    regular = photo(eligible["profile"])
    top = member("vvip")
    vip = member("vip")
    assert cover() == str(top.pk)
    feed = client.get("/api/v1/profiles/featured/?tier=all").json()["results"]
    assert [row["card_photo_id"] for row in feed] == [str(top.pk), str(vip.pk), str(regular.pk)]
    Profile.objects.filter(pk=top.profile_id).update(paused=True)
    assert cover() == str(vip.pk)
    ProfilePhoto.objects.filter(pk=vip.pk).update(status=ProfileVideo.Status.PENDING)
    assert cover() == str(regular.pk)
    Profile.objects.filter(pk=regular.profile_id).update(publication_consent=False)
    assert cover() is None


@pytest.mark.django_db
def test_new_profile_card_and_edit_alert_lifecycle(eligible, monkeypatch, settings, django_capture_on_commit_callbacks):
    from apps.announcements import tasks
    from apps.announcements.models import ConsoleDevice

    profile = eligible["profile"]
    client = APIClient()
    public = "/api/v1/profiles/"
    assert client.get(public).json()["results"][0]["is_new"] is True
    Profile.objects.filter(pk=profile.pk).update(created_at=timezone.now() - timedelta(days=8))
    assert client.get(public).json()["results"][0]["is_new"] is False
    client.force_login(eligible["owner"])
    endpoint = "/api/v1/profile/me/"
    queued = []
    sent = []
    settings.WEB_PUSH_PRIVATE_KEY = "mock"
    settings.WEB_PUSH_CONTACT = "mailto:test@example.test"
    settings.ADMIN_EMAIL_DOMAINS = {"example.test"}
    staff = get_user_model().objects.create_superuser("alerts@example.test", None)
    staff_browser = APIClient()
    staff_browser.force_login(staff)
    ConsoleDevice.objects.create(owner=staff, session_id=staff_browser.session.session_key, endpoint="https://web.push.apple.com/testonly")
    ConsoleDevice.objects.create(owner=profile.owner, session_id=client.session.session_key, endpoint="https://web.push.apple.com/testonly2")
    monkeypatch.setattr(tasks.send_edit_alert, "delay", lambda *args: queued.append(args))
    monkeypatch.setattr(tasks, "delivery_key", lambda: object())
    monkeypatch.setattr(tasks, "notify", lambda device, key: sent.append(device.owner_id))
    with django_capture_on_commit_callbacks(execute=True):
        for name in ("One", "One", "Two"):
            assert client.put(endpoint, {"display_name": name}, format="json").status_code == 200
        assert not queued
    assert len(queued) == 2 and tasks.outstanding().count() == 1
    tasks.send_edit_alert(*queued[0])
    assert not sent
    tasks.send_edit_alert(*queued[1])
    tasks.send_edit_alert(*queued[1])
    assert sent == [staff.pk]
    cases = []
    monkeypatch.setattr(tasks.send_report_alert, "delay", cases.append)
    with django_capture_on_commit_callbacks(execute=True):
        for reason in ("other", "withdraw", "exploitation"):
            assert client.post(public + str(profile.pk) + "/report/", {"reason": reason}, format="json").status_code == 201
        assert not cases
    assert len(cases) == 2
    ContentReport.objects.filter(pk=cases[1]).update(status="resolved")
    for pk in (cases[0], cases[0], cases[1]):
        tasks.send_report_alert(pk)
    assert sent == [staff.pk, staff.pk]
    assert client.get(public).json()["results"][0]["display_name"] == "Fixture"
    review_edit(profile, "reject")
    assert not tasks.outstanding().exists()
    Profile.objects.filter(pk=profile.pk).update(moderation_status="pending")
    assert client.put(endpoint, {"display_name": "Three"}, format="json").json()["moderation_status"] == "draft"
    assert tasks.outstanding().get().listing_edit["status"] == "draft"
    assert client.post(endpoint + "submit/").status_code == 200
    assert not tasks.outstanding().exists()


@pytest.mark.django_db
def test_priority_reports_and_owner_withdrawal(eligible):
    from config.review_alerts import summary

    profile = eligible["profile"]
    client = APIClient(enforce_csrf_checks=True)
    client.default_format = "json"
    request = "/api/v1/safety/report/"
    assert client.post(request, {"reason": "withdraw"}).status_code == 403
    headers = {"HTTP_X_CSRFTOKEN": client.get("/api/v1/auth/session/").json()["csrf_token"]}
    assert client.post(request, {"reason": "withdraw"}, **headers).status_code == 400
    assert client.post(request, {"reason": "withdraw", "details": "Missing listing", "held": True},
                       **headers).status_code == 201
    case = ContentReport.objects.get(scope="request")
    assert case.needs_priority and not case.held
    with override_settings(ROOT_URLCONF="config.owner_urls"):
        assert summary()["items"][0]["name"] == f"Safety report #{case.pk}"
    photo = ProfilePhoto.objects.create(profile=profile, data=b"photo", kind="main",
                                        status="approved", consented_at=timezone.now())
    detail = f"/api/v1/profiles/{profile.pk}/"
    report = detail + "report/"
    payload = {"reason": "removal", "media_id": photo.pk}
    assert client.post(report, {**payload, "media_id": profile.pk}, **headers).status_code == 404
    assert client.post(report, payload, **headers).status_code == 201
    media = ContentReport.objects.get(media_id=photo.pk)
    assert media.scope == "media" and media.profile_id == profile.pk
    media.held = True
    media.save()
    assert client.get(detail).json()["photos"] == []
    assert client.get(f"/api/v1/photos/{photo.pk}/file/").status_code == 404
    for _ in range(2):
        assert client.post(report, {"reason": "withdraw"}, **headers).status_code == 201
    holds = ContentReport.objects.filter(scope="profile")
    holds.update(held=True, status="resolved")
    assert client.get(detail).status_code == 404
    holds.filter(pk=holds.first().pk).update(held=False)
    assert client.get(detail).status_code == 404
    holds.update(held=False)
    assert client.get(detail).status_code == 200
    endpoint = "/api/v1/safety/withdraw/"
    assert client.post(endpoint, {"scope": "profile"}, **headers).status_code == 403
    client.force_login(get_user_model().objects.create_user("stranger@example.test"))
    assert client.post(endpoint, {"scope": "profile", "id": profile.pk}, **headers).status_code == 404
    client.force_login(profile.owner)
    assert client.post(endpoint, {"scope": "profile"}).status_code == 403
    for _ in range(2):
        assert client.post(endpoint, {"scope": "profile"}, **headers).status_code == 204
    profile.refresh_from_db()
    assert not profile.publication_consent and profile.moderation_status == "approved"
    assert ContentReport.objects.filter(details__startswith="Account holder").count() == 1
    assert client.get(detail).status_code == 404
