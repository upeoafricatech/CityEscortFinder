import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.accounts.models import ListingOnboarding
from apps.locations.models import Area, City, Country, Region
from apps.profiles.models import Profile

pytestmark = pytest.mark.django_db


@pytest.fixture
def workspace():
    owner = get_user_model().objects.create_user("dashboard@example.test")
    assert not owner.has_usable_password()
    country = Country.objects.create(
        code="KE", name="Kenya", currency="KES", listed_in_directory=True
    )
    region = Region.objects.create(country=country, name="Nairobi")
    city = City.objects.create(region=region, name="Nairobi", listed_in_directory=True)
    client = APIClient()
    client.force_authenticate(owner)
    return client, owner, city


def test_profile_privacy_changes_require_review_and_do_not_grant_consent(workspace):
    client, owner, city = workspace
    profile = Profile.objects.create(
        owner=owner,
        city=city,
        display_name="Original",
        contact_phone="+254700000000",
        share_contact=True,
        share_viber=True,
        moderation_status=Profile.Moderation.APPROVED,
    )
    result = client.put(
        "/api/v1/profile/me/",
        {
            "display_name": "Updated",
            "introduction": "Updated introduction",
            "gender": "woman",
            "show_age": True,
            "share_contact": False,
            "share_viber": False,
        },
        format="json",
    )
    assert result.status_code == 200, result.data
    profile.refresh_from_db()
    assert profile.display_name == "Original"
    assert profile.listing_edit["changes"]["display_name"] == "Updated"
    assert profile.moderation_status == Profile.Moderation.APPROVED
    assert profile.show_age and not profile.share_contact and not profile.share_viber
    assert not profile.publication_consent and not result.data["published"]
    assert not result.data["age_verified_at"] and not result.data["identity_verified_at"]


def test_agency_settings_update_preserves_location_and_step(workspace):
    client, owner, city = workspace
    area = Area.objects.create(city=city, name="Westlands", approved=True)
    setup = ListingOnboarding.objects.create(
        owner=owner,
        country=city.region.country,
        kind=ListingOnboarding.Kind.ORGANISATION,
        step=4,
        agency_city=city,
        agency_area=area,
        agency_name="Original",
    )
    path = "/api/v1/auth/onboarding/"
    values = {
        "agency_name": "Updated studio",
        "agency_description": "Updated description",
        "agency_website": "",
        "agency_contact_phone": "",
        "agency_area": str(area.pk),
        "agency_consent": False,
    }
    assert client.post(path, values, format="json").status_code == 405
    result = client.put(path, values, format="json")
    assert result.status_code == 200, result.data
    setup.refresh_from_db()
    assert setup.agency_name == "Updated studio"
    assert setup.agency_area_id == area.pk and setup.agency_city_id == city.pk
    assert not setup.agency_consent and setup.step == 4
    assert result.data["agency_listing"] is None
    assert client.get(path).json()["agency_name"] == setup.agency_name


def test_guest_and_other_members_cannot_change_private_settings(workspace):
    client, owner, city = workspace
    profile = Profile.objects.create(owner=owner, city=city, display_name="Original")
    other = get_user_model().objects.create_user("separate@example.test")
    path = "/api/v1/profile/me/"
    assert APIClient().put(path, {}, format="json").status_code in (401, 403)
    client.force_authenticate(other)
    assert client.get(path).json() is None
    result = client.put(
        path, {"id": str(profile.pk), "display_name": "Separate"}, format="json"
    )
    assert result.status_code == 200, result.data
    profile.refresh_from_db()
    assert profile.display_name == "Original"
    assert Profile.objects.get(owner=other).display_name == "Separate"


def test_profile_trash_keeps_billing_and_account_deletion_checks_email(workspace):
    client, owner, city = workspace
    profile = Profile.objects.create(owner=owner, city=city, display_name="Original")
    preferences = "/api/v1/billing/me/preferences/"
    values = {"billing_name": "Member", "receipt_email": "receipts@example.test"}
    assert client.put(preferences, values, format="json").status_code == 200
    assert client.delete("/api/v1/profile/me/").status_code == 204
    profile.refresh_from_db()
    owner.refresh_from_db()
    assert profile.trashed_at and owner.is_active and not owner.trashed_at
    assert client.get(preferences).json() == values
    delete = "/api/v1/auth/delete-account/"
    wrong = client.post(delete, {"email": "other@example.test"}, format="json")
    assert wrong.status_code == 400
    owner.refresh_from_db()
    assert owner.is_active
    result = client.post(delete, {"email": owner.email}, format="json")
    assert result.status_code == 204
    owner.refresh_from_db()
    assert owner.trashed_at and owner.sessions_revoked_at and not owner.is_active


def test_established_listing_cannot_change_account_type(workspace):
    client, owner, city = workspace
    ListingOnboarding.objects.create(owner=owner, country=city.region.country)
    Profile.objects.create(
        owner=owner,
        city=city,
        display_name="Original",
        publication_preferences_confirmed=True,
    )
    path = "/api/v1/auth/onboarding/"
    assert client.get(path).json()["listing_kind_locked"]
    response = client.put(path, {"kind": "organisation"}, format="json")
    assert response.status_code == 400
    assert client.get(path).json()["kind"] == "individual"


def test_agency_countdown_is_independent_of_publication(workspace):
    from datetime import timedelta

    from django.utils import timezone

    from apps.locations.models import MassageAgency
    from apps.subscriptions.models import MembershipPlan, Subscription

    client, owner, city = workspace
    ListingOnboarding.objects.create(owner=owner, kind="organisation", agency_city=city, step=5)
    MassageAgency.objects.create(owner=owner, name="Test studio", city=city)
    path = "/api/v1/auth/onboarding/"
    assert client.get(path).json()["agency_listing"]["membership_end"] is None
    now = timezone.now()
    plan = MembershipPlan.objects.create(name="Agency Diamond", slug="agency-diamond", audience="organisation")
    term = Subscription.objects.create(owner=owner, plan=plan, country_id="KE", status="active",
                                       starts_at=now, ends_at=now + timedelta(days=30))
    listing = client.get(path).json()["agency_listing"]
    assert listing["status"] != "live"
    assert listing["membership_end"] == term.ends_at.isoformat()
    assert (listing["limit"], listing["used"]) == (10, 0)
    term.status = Subscription.Status.SUSPENDED
    term.save()
    assert client.get(path).json()["agency_listing"]["membership_end"] is None
