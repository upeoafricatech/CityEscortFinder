from time import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib import admin
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.accounts.models import ListingOnboarding
from apps.locations.models import Area, City, Country, Region
from apps.profiles.models import Profile
from apps.subscriptions.models import MembershipPlan, MembershipRate


@pytest.mark.django_db
def test_google_button_requires_signed_credential_and_session_nonce(
    settings, monkeypatch
):
    settings.GOOGLE_CLIENT_ID = "local-test-client"
    settings.GOOGLE_CLIENT_SECRET = ""
    signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(
        "apps.accounts.google.GOOGLE_KEYS.get_signing_key_from_jwt",
        lambda _: SimpleNamespace(key=signing_key.public_key()),
    )
    client = APIClient(enforce_csrf_checks=True)
    session = client.get("/api/v1/auth/session/").json()
    assert session["google_available"]
    csrf = {"HTTP_X_CSRFTOKEN": session["csrf_token"]}
    prepare = "/api/v1/auth/google/prepare/"
    complete = "/api/v1/auth/google/credential/"
    values = {
        "register": True,
        "selection": {"plan": "vip", "country": "KE", "days": 15},
    }
    assert client.post(prepare, values, format="json", **csrf).status_code == 400
    assert client.post(prepare, values, format="json").status_code == 403
    assert (
        "terms_accepted"
        in client.post(
            prepare, {**values, "adult_policy": True}, format="json", **csrf
        ).json()
    )
    config = client.post(
        prepare,
        {**values, "adult_policy": True, "terms_accepted": True},
        format="json",
        **csrf,
    ).json()
    assert config["client_id"] == settings.GOOGLE_CLIENT_ID
    claims = {
        "iss": "https://accounts.google.com",
        "aud": settings.GOOGLE_CLIENT_ID,
        "iat": int(time()),
        "exp": int(time()) + 90,
        "sub": "google-button-user",
        "nonce": config["nonce"],
        "email": "google-button-user@gmail.com",
        "email_verified": True,
    }

    def send(key=signing_key, **override):
        token = jwt.encode({**claims, **override}, key, algorithm="RS256")
        return client.post(complete, {"credential": token}, format="json", **csrf)

    assert send(other_key).status_code == 400
    assert send(nonce="other-session").status_code == 400
    assert send(aud="other-client").status_code == 400
    assert not get_user_model().objects.filter(google_subject=claims["sub"]).exists()
    assert send().json() == {"next": "/onboarding?plan=vip&country=KE&days=15"}
    assert (
        client.get("/api/v1/auth/session/").json()["account"]["email"]
        == claims["email"]
    )


@pytest.mark.django_db
def test_google_registration_uses_bound_state_once_without_linking_email(
    settings, monkeypatch
):
    settings.GOOGLE_CLIENT_ID = "test-google-client"
    settings.GOOGLE_CLIENT_SECRET = "test-google-secret"
    client = APIClient(enforce_csrf_checks=True)
    start = "/api/v1/auth/google/start/"
    callback = "/api/v1/auth/google/callback/"
    values = {"register": True, "adult_policy": True, "terms_accepted": True}
    assert client.post(start, values, format="json").status_code == 403

    def begin():
        csrf = client.get("/api/v1/auth/session/").json()["csrf_token"]
        response = client.post(start, values, format="json", HTTP_X_CSRFTOKEN=csrf)
        assert response.status_code == 200
        parsed = urlsplit(response.json()["url"])
        assert parsed.hostname == "accounts.google.com"
        params = parse_qs(parsed.query)
        assert params["code_challenge_method"] == ["S256"]
        return params["state"][0], params["nonce"][0]

    state, nonce = begin()
    calls = []

    def exchange(code, verifier):
        calls.append((code, verifier))
        return {
            "nonce": nonce,
            "iss": "https://accounts.google.com",
            "aud": settings.GOOGLE_CLIENT_ID,
            "iat": int(time()),
            "exp": int(time()) + 60,
            "sub": "google-a",
            "email": "member@example.test",
            "email_verified": True,
        }

    monkeypatch.setattr("apps.accounts.google.exchange_claims", exchange)
    assert client.get(callback, {"state": "wrong", "code": "sample"}).url.endswith(
        "google=restart"
    )
    assert calls == []
    state, nonce = begin()
    assert client.get(callback, {"state": state, "code": "sample"}).url == "/onboarding"
    assert len(calls) == 1
    assert client.get(callback, {"state": state, "code": "sample"}).url.endswith(
        "google=restart"
    )
    user = get_user_model().objects.get(email="member@example.test")
    assert user.google_subject == "google-a"
    assert (
        user.email_verified_at
        and user.adult_policy_acknowledged_at
        and user.terms_accepted_at
    )
    assert not user.has_usable_password()
    assert not Profile.objects.filter(owner=user).exists()

    client = APIClient(enforce_csrf_checks=True)
    state, nonce = begin()
    existing = get_user_model().objects.create_user("existing@example.test")

    def conflicting_claims(code, verifier):
        return {**exchange(code, verifier), "email": existing.email, "sub": "unlinked"}

    monkeypatch.setattr("apps.accounts.google.exchange_claims", conflicting_claims)
    assert client.get(callback, {"state": state, "code": "sample"}).url.endswith(
        "google=email"
    )
    existing.refresh_from_db()
    assert existing.google_subject is None
    assert client.get("/api/v1/auth/session/").json()["account"] is None


@pytest.mark.django_db
def test_agency_setup_is_private_and_rates_match_kind_and_country(settings):
    settings.DEBUG = True
    settings.PRICING_PREVIEW = True
    country = Country.objects.create(
        code="XZ", name="Test market", currency="KES", listed_in_directory=True
    )
    region = Region.objects.create(country=country, name="Test region")
    city = City.objects.create(
        region=region, name="Test town", listed_in_directory=True
    )
    agency = MembershipPlan.objects.create(
        slug="agency-test", name="Agency Test", audience="organisation"
    )
    individual = MembershipPlan.objects.create(
        slug="individual-test", name="Individual Test", audience="individual"
    )
    for plan in (agency, individual):
        MembershipRate.objects.create(
            plan=plan, country=country, duration_days=30, amount="1000.00"
        )
    client = APIClient(enforce_csrf_checks=True)
    path = "/api/v1/auth/onboarding/"
    assert client.get(path).status_code == 403
    client.force_login(get_user_model().objects.create_user("owner@example.test"))
    csrf = client.get("/api/v1/auth/session/").json()["csrf_token"]

    def save(values):
        return client.put(path, values, format="json", HTTP_X_CSRFTOKEN=csrf)

    draft = {
        "kind": "organisation",
        "step": 5,
        "agency_name": "Example studio",
        "agency_city": str(city.id),
    }
    choice = {"plan": agency.slug, "country": country.code, "days": 30}
    assert client.put(path, draft, format="json").status_code == 403
    assert save({**draft, "selection": {**choice, "country": "KE"}}).status_code == 400
    assert (
        save({**draft, "selection": {**choice, "plan": individual.slug}}).status_code
        == 400
    )
    assert save({**draft, "agency_website": "http://example.test"}).status_code == 400
    assert save({**draft, "selection": choice}).json()["selected_plan"] == choice
    assert client.get(path).json()["agency_name"] == "Example studio"
    settings.PRICING_PREVIEW = False
    assert save({"selection": choice}).status_code == 400
    settings.PRICING_PREVIEW = True
    settings.DEBUG = False
    assert save({"selection": choice}).status_code == 400
    assert save({"kind": "individual", "step": 0}).json()["selected_plan"] is None
    assert client.get(path).json()["agency_name"] == "Example studio"
    client.force_login(get_user_model().objects.create_user("other@example.test"))
    assert client.get(path).json()["agency_name"] == ""
    assert admin.site.is_registered(ListingOnboarding)


@pytest.mark.django_db
def test_listing_type_changes_preserve_existing_profile_and_restore_its_market():
    from importlib import import_module

    from django.apps import apps
    from django.db import connection

    kenya = Country.objects.create(
        code="KE", name="Kenya", currency="KES", listed_in_directory=True
    )
    uganda = Country.objects.create(
        code="UG", name="Uganda", currency="UGX", listed_in_directory=True
    )
    city = City.objects.create(
        region=Region.objects.create(country=kenya, name="Nairobi"),
        name="Nairobi",
        listed_in_directory=True,
    )
    users = get_user_model().objects
    owner = users.create_user("approved-profile@example.test")
    profile = Profile.objects.create(
        owner=owner,
        city=city,
        display_name="Existing listing",
        moderation_status=Profile.Moderation.APPROVED,
        publication_consent=True,
    )
    draft = ListingOnboarding.objects.create(
        owner=owner, kind="organisation", country=uganda, step=0
    )
    migration = import_module(
        "apps.accounts.migrations.0006_restore_individual_onboarding"
    )
    migration.restore_individual_onboarding(
        apps, SimpleNamespace(connection=connection)
    )
    draft.refresh_from_db()
    assert (draft.kind, draft.country_id, draft.step) == ("individual", "KE", 5)

    client = APIClient()
    client.force_login(owner)
    endpoint = "/api/v1/auth/onboarding/"
    assert client.get(endpoint).json()["listing_kind_locked"] is True
    assert (
        client.put(
            endpoint, {"kind": "organisation", "step": 6}, format="json"
        ).status_code
        == 400
    )
    assert (
        client.put(
            endpoint, {"kind": "individual", "step": 6}, format="json"
        ).status_code
        == 200
    )
    profile.refresh_from_db()
    assert (profile.city, profile.moderation_status, profile.publication_consent) == (
        city,
        Profile.Moderation.APPROVED,
        True,
    )

    owner = users.create_user("unfinished-profile@example.test")
    Profile.objects.create(owner=owner, city=city, display_name="Personal draft")
    draft = ListingOnboarding.objects.create(
        owner=owner, kind="organisation", country=uganda, step=0
    )
    client.force_login(owner)
    saved = client.put(
        endpoint, {"kind": "individual", "step": 6}, format="json"
    ).json()
    assert (saved["kind"], saved["country"], saved["listing_kind_locked"]) == (
        "individual",
        "KE",
        False,
    )
    saved = client.put(
        endpoint, {"kind": "organisation", "step": 6}, format="json"
    ).json()
    assert saved["kind"] == "organisation" and saved["country"] is None
    assert Profile.objects.get(owner=owner).city == city


@pytest.mark.django_db
def test_verified_onboarding_owner_can_add_shared_locations_in_a_closed_market():
    country = Country.objects.create(
        code="KE", name="Kenya", currency="KES", listed_in_directory=True
    )
    Country.objects.create(code="UG", name="Uganda", currency="UGX")
    foreign_region = Region.objects.create(country_id="UG", name="Central")
    foreign_city = City.objects.create(
        region=foreign_region, name="Kampala", listed_in_directory=True
    )
    client = APIClient(enforce_csrf_checks=True)
    endpoint = "/api/v1/location-catalog/add/"
    assert client.post(endpoint, {}, format="json").status_code == 403
    owner = get_user_model().objects.create_user("town-owner@example.test")
    client.force_login(owner)
    csrf = client.get("/api/v1/auth/session/").json()["csrf_token"]
    values = {"country": "KE", "name": "  Sultan   Hamud  "}

    def add(**changes):
        return client.post(
            endpoint, {**values, **changes}, format="json", HTTP_X_CSRFTOKEN=csrf
        )

    assert add().status_code == 403
    owner.email_verified_at = "2026-11-29T09:00:00Z"
    owner.save(update_fields=["email_verified_at"])
    assert client.post(endpoint, values, format="json").status_code == 403
    assert add(country="UG").status_code == 400
    assert add(city=str(foreign_city.pk)).status_code == 400
    city = add().json()["city"]
    assert city["name"] == "Sultan Hamud"
    assert add(name="sultan hamud").json() == {"city": city, "area": None}
    parent = add(city=city["id"], name="Railway Estate").json()["area"]
    local = add(city=city["id"], parent=parent["id"], name="Market Quarter").json()[
        "area"
    ]
    assert local["parent"] == parent["id"]
    assert add(city=city["id"], parent=local["id"], name="Invalid").status_code == 400
    assert (
        add(city=city["id"], parent=parent["id"], name="Railway Estate").status_code
        == 400
    )

    guest = APIClient()
    catalog = guest.get("/api/v1/location-catalog/").json()
    assert city in catalog["cities"]
    assert parent in catalog["areas"] and local in catalog["areas"]
    assert not guest.get("/api/v1/locations/").json()["cities"]
    country.refresh_from_db()
    assert not country.enabled
    assert (
        client.put(
            "/api/v1/profile/me/",
            {"city": city["id"], "area": local["id"]},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        ).status_code
        == 200
    )


@pytest.mark.django_db
def test_listed_country_catalogue_and_onboarding_share_admin_visibility():
    country = Country.objects.create(code="GH", name="Ghana", currency="GHS")
    region = country.regions.create(name="Greater Accra")
    city = region.cities.create(name="Accra", listed_in_directory=True)
    location = city.areas.create(name="Osu")
    area = city.areas.create(name="Oxford Street", parent=location)
    owner = get_user_model().objects.create_user("ghana-draft@example.test")
    client = APIClient()
    client.force_login(owner)
    catalog = "/api/v1/location-catalog/"
    onboarding = "/api/v1/auth/onboarding/"
    assert client.get(catalog).json()["countries"] == []
    assert client.get(onboarding).status_code == 200
    assert (
        client.put(onboarding, {"country": country.pk}, format="json").status_code
        == 400
    )

    country.listed_in_directory = True
    country.save(update_fields=["listed_in_directory"])
    data = client.get(catalog).json()
    assert data["countries"][0]["calling_code"] == "+233"
    assert data["countries"][0]["enabled"] is False
    assert data["cities"][0]["id"] == str(city.pk)
    assert {item["id"] for item in data["areas"]} == {str(location.pk), str(area.pk)}
    assert (
        client.put(onboarding, {"country": country.pk}, format="json").status_code
        == 200
    )
    profile = client.put(
        "/api/v1/profile/me/",
        {
            "phone_country": country.pk,
            "contact_phone": "024 123 4567",
            "city": city.pk,
            "area": area.pk,
        },
        format="json",
    )
    assert profile.status_code == 200
    assert profile.json()["contact_phone"] == "+233241234567"
    assert (
        client.put(
            "/api/v1/profile/me/", {"contact_phone": "+254700000000"}, format="json"
        ).status_code
        == 400
    )
    location.approved = False
    location.save(update_fields=["approved"])
    assert client.get(catalog).json()["areas"] == []
    city.listed_in_directory = False
    city.save(update_fields=["listed_in_directory"])
    assert client.get(catalog).json()["cities"] == []


@pytest.mark.parametrize(
    ("country", "calling_code", "local_number", "normalized"),
    [
        ("KE", "+254", "0712 345 678", "+254712345678"),
        ("GB", "+44", "020 8366 1177", "+442083661177"),
        ("CA", "+1", "(416) 555-0123", "+14165550123"),
        ("JP", "+81", "090-1234-5678", "+819012345678"),
        ("AU", "+61", "0412 345 678", "+61412345678"),
        ("BR", "+55", "(11) 91234-5678", "+5511912345678"),
    ],
)
def test_global_numbering_plans(country, calling_code, local_number, normalized):
    from apps.locations.contact import (
        calling_code_for_country,
        normalize_whatsapp_number,
    )

    assert calling_code_for_country(country) == calling_code
    assert normalize_whatsapp_number(local_number, country) == normalized
    assert normalize_whatsapp_number(normalized, country) == normalized


@pytest.mark.django_db
def test_onboarding_contact_locks_city_and_agency_neighbourhood():
    kenya = Country.objects.create(
        code="KE", name="Kenya", currency="KES", listed_in_directory=True
    )
    uganda = Country.objects.create(
        code="UG", name="Uganda", currency="UGX", listed_in_directory=True
    )
    mombasa = City.objects.create(
        region=Region.objects.create(name="Mombasa", country=kenya),
        name="Mombasa",
        listed_in_directory=True,
    )
    kampala = City.objects.create(
        region=Region.objects.create(name="Central", country=uganda),
        name="Kampala",
        listed_in_directory=True,
    )
    bamburi = Area.objects.create(city=mombasa, name="Bamburi")
    child = Area.objects.create(city=mombasa, parent=bamburi, name="Fisheries")
    client = APIClient()
    client.force_login(
        get_user_model().objects.create_user("onboarding-market@example.test")
    )
    setup = "/api/v1/auth/onboarding/"
    assert (
        client.put(setup, {"step": 6, "country": "KE"}, format="json").json()["country"]
        == "KE"
    )
    assert (
        client.put(
            "/api/v1/profile/me/", {"city": str(kampala.pk)}, format="json"
        ).status_code
        == 400
    )
    assert (
        client.put(
            setup,
            {"kind": "organisation", "agency_contact_phone": "+256712345678"},
            format="json",
        ).status_code
        == 400
    )
    agency = {
        "kind": "organisation",
        "agency_contact_phone": "+254 712 345 678",
        "agency_city": str(mombasa.pk),
        "agency_area": str(child.pk),
    }
    data = client.put(setup, agency, format="json")
    assert data.status_code == 200
    assert data.json()["agency_contact_phone"] == "+254712345678"
    assert data.json()["agency_area"] == str(child.pk)


@pytest.mark.django_db
def test_individual_onboarding_saves_listed_closed_market_draft_without_publishing(
    settings,
):
    settings.DEBUG = True
    settings.PRICING_PREVIEW = True
    country = Country.objects.create(
        code="KE", name="Kenya", currency="KES", listed_in_directory=True, enabled=False
    )
    region = Region.objects.create(country=country, name="Nairobi City County")
    city = City.objects.create(region=region, name="Nairobi", listed_in_directory=True)
    parent = Area.objects.create(city=city, name="Westlands")
    local = Area.objects.create(city=city, name="Spring Valley", parent=parent)
    plan = MembershipPlan.objects.create(
        slug="vip", name="VIP", audience="individual", directory_tier="vip"
    )
    MembershipRate.objects.create(
        plan=plan, country=country, duration_days=15, amount="1950.00"
    )
    owner = get_user_model().objects.create_user(
        "draft-owner@example.test",
        email_verified_at="2026-11-29T09:00:00Z",
        adult_policy_acknowledged_at="2026-11-29T09:00:00Z",
    )
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(owner)
    csrf = client.get("/api/v1/auth/session/").json()["csrf_token"]
    header = {"HTTP_X_CSRFTOKEN": csrf}

    saved = client.put(
        "/api/v1/profile/me/",
        {
            "display_name": "Onboarding draft",
            "city": str(city.id),
            "area": str(local.id),
            "publication_consent": True,
        },
        format="json",
        **header,
    )
    assert saved.status_code == 200
    assert saved.json()["area"] == str(local.id)
    assert not Profile.objects.published().exists()
    assert (
        client.post(
            "/api/v1/profile/me/submit/", {}, format="json", **header
        ).status_code
        == 400
    )

    choice = {"plan": "vip", "country": "KE", "days": 15}
    onboarding = client.put(
        "/api/v1/auth/onboarding/",
        {"kind": "individual", "step": 5, "selection": choice},
        format="json",
        **header,
    )
    assert onboarding.status_code == 200
    assert onboarding.json()["selected_plan"] == choice


@pytest.mark.django_db
def test_google_auth_rejects_unverified_cancelled_and_staff_accounts(
    settings, monkeypatch
):
    settings.GOOGLE_CLIENT_ID = "test-google-client"
    settings.GOOGLE_CLIENT_SECRET = "test-google-secret"
    client = APIClient(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/auth/session/").json()["csrf_token"]
    header = {"HTTP_X_CSRFTOKEN": csrf}

    assert (
        client.post(
            "/api/v1/auth/google/start/",
            {"register": True, "adult_policy": False},
            format="json",
            **header,
        ).status_code
        == 400
    )

    def start(register):
        response = client.post(
            "/api/v1/auth/google/start/",
            {"register": register, "adult_policy": True, "terms_accepted": register},
            format="json",
            **header,
        )
        assert response.status_code == 200
        params = parse_qs(urlsplit(response.json()["url"]).query)
        return params["state"][0], params["nonce"][0]

    state, _ = start(True)
    assert client.get("/api/v1/auth/google/callback/", {"state": state}).url.endswith(
        "google=restart"
    )

    state, nonce = start(False)
    monkeypatch.setattr(
        "apps.accounts.google.exchange_claims",
        lambda code, verifier: {
            "nonce": nonce,
            "iss": "https://accounts.google.com",
            "aud": settings.GOOGLE_CLIENT_ID,
            "iat": int(time()),
            "exp": int(time()) + 60,
            "sub": "google-new",
            "email": "unknown-google@example.test",
            "email_verified": True,
        },
    )
    assert client.get(
        "/api/v1/auth/google/callback/", {"state": state, "code": "abc"}
    ).url.endswith("google=register")

    state, nonce = start(True)
    monkeypatch.setattr(
        "apps.accounts.google.exchange_claims",
        lambda code, verifier: {
            "nonce": nonce,
            "iss": "https://accounts.google.com",
            "aud": settings.GOOGLE_CLIENT_ID,
            "iat": int(time()),
            "exp": int(time()) + 60,
            "sub": "google-unverified",
            "email": "unverified@example.test",
            "email_verified": False,
        },
    )
    assert client.get(
        "/api/v1/auth/google/callback/", {"state": state, "code": "abc"}
    ).url.endswith("google=failed")

    get_user_model().objects.create_user(
        "staff-google@example.test", is_staff=True, google_subject="google-staff"
    )
    state, nonce = start(False)
    monkeypatch.setattr(
        "apps.accounts.google.exchange_claims",
        lambda code, verifier: {
            "nonce": nonce,
            "iss": "https://accounts.google.com",
            "aud": settings.GOOGLE_CLIENT_ID,
            "iat": int(time()),
            "exp": int(time()) + 60,
            "sub": "google-staff",
            "email": "staff-google@example.test",
            "email_verified": True,
        },
    )
    assert client.get(
        "/api/v1/auth/google/callback/", {"state": state, "code": "abc"}
    ).url.endswith("google=failed")
