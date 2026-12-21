import re

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from rest_framework.test import APIClient

PASSWORD = "cypress-unfolds-late-8742"
NEW_PASSWORD = "delta-trail-lantern-6971"


def write(client, route, data=None):
    csrf = client.get("/api/v1/auth/session/").json()["csrf_token"]
    return client.post(
        f"/api/v1/auth/{route}/", data or {}, format="json", HTTP_X_CSRFTOKEN=csrf
    )


def email_token(message):
    match = re.search(r"#uid=([a-f0-9-]+)&token=([a-z0-9-]+)", message.body)
    assert match
    return {"uid": match.group(1), "token": match.group(2)}


@pytest.mark.django_db
def test_registration_session_email_and_logout():
    client = APIClient(enforce_csrf_checks=True)
    credentials = {
        "email": "MEMBER@example.test",
        "display_name": "  Sky  Rose ",
        "password": PASSWORD,
        "adult_policy": True,
        "terms_accepted": True,
    }
    assert (
        client.post("/api/v1/auth/register/", credentials, format="json").status_code
        == 403
    )
    assert (
        write(client, "register", {**credentials, "adult_policy": False}).status_code
        == 400
    )
    assert (
        "terms_accepted"
        in write(client, "register", {**credentials, "terms_accepted": False}).json()
    )
    response = write(client, "register", credentials)
    assert response.status_code == 201
    assert response.json()["account"]["email"] == "member@example.test"
    assert get_user_model().objects.get().password.startswith("argon2")
    assert get_user_model().objects.get().terms_accepted_at
    assert client.get("/api/v1/auth/onboarding/").json()["preferred_name"] == "Sky Rose"
    assert not get_user_model().objects.get().get_full_name()
    csrf = {"HTTP_X_CSRFTOKEN": response.json()["csrf_token"]}
    draft = "/api/v1/profile/me/"
    assert client.put(draft, {}, format="json", **csrf).json()["display_name"] == "Sky Rose"
    assert client.put(draft, {"display_name": "Nova"}, format="json", **csrf).status_code == 200
    assert client.put(draft, {}, format="json", **csrf).json()["display_name"] == "Nova"
    assert response["Cache-Control"] == "private, no-store"
    assert response.cookies["sessionid"]["httponly"]
    assert len(mail.outbox) == 1
    assert write(client, "verify/resend").status_code == 204
    token = email_token(mail.outbox[-1])
    assert write(client, "verify", token).status_code == 204
    assert write(client, "verify", token).status_code == 400
    assert client.get("/api/v1/auth/session/").json()["account"]["email_verified_at"]
    assert write(client, "logout").status_code == 204
    assert client.get("/api/v1/auth/session/").json()["account"] is None
    assert write(client, "verify/resend").status_code == 403
    assert write(client, "login", credentials).status_code == 200


@pytest.mark.django_db
def test_password_reset_is_single_use_and_revokes_existing_session():
    owner = get_user_model().objects.create_user("owner@example.test", PASSWORD)
    current = APIClient(enforce_csrf_checks=True)
    current.force_login(owner)
    outsider = APIClient(enforce_csrf_checks=True)
    assert (
        write(
            outsider, "password/forgot", {"email": "unknown@example.test"}
        ).status_code
        == 204
    )
    assert len(mail.outbox) == 0
    assert write(outsider, "password/forgot", {"email": owner.email}).status_code == 204
    link = {**email_token(mail.outbox[-1]), "password": NEW_PASSWORD}
    assert write(outsider, "password/reset", link).status_code == 204
    assert write(outsider, "password/reset", link).status_code == 400
    assert current.get("/api/v1/auth/session/").json()["account"] is None
    assert (
        write(
            outsider, "login", {"email": owner.email, "password": PASSWORD}
        ).status_code
        == 400
    )
    assert (
        write(
            outsider, "login", {"email": owner.email, "password": NEW_PASSWORD}
        ).status_code
        == 200
    )


@pytest.mark.django_db
def test_suspended_account_is_signed_out_and_cannot_log_in():
    user = get_user_model().objects.create_user("suspended@example.test", PASSWORD)
    client = APIClient()
    client.force_login(user)
    user.is_active = False
    user.save(update_fields=["is_active"])
    assert client.get("/api/v1/profile/me/").status_code == 403
    assert (
        write(client, "login", {"email": user.email, "password": PASSWORD}).status_code
        == 400
    )


@pytest.mark.django_db
def test_private_session_initials():
    from apps.profiles.models import Profile

    member = get_user_model().objects.create_user("test@example.invalid")
    client = APIClient()
    client.force_login(member)
    url = "/api/v1/auth/session/"
    assert client.get(url).json()["account"]["initials"] == "T"
    Profile.objects.create(owner=member, display_name="Demo Sample")
    assert client.get(url).json()["account"]["initials"] == "DS"
    client.logout()
    assert client.get(url).json()["account"] is None

@pytest.mark.django_db
@pytest.mark.parametrize("name", ["", "   ", "my@example.test", "X" * 61, "1234"])
def test_registration_public_name(name):
    response = write(APIClient(), "register", {
        "email": "member@example.test", "display_name": name, "password": PASSWORD,
        "adult_policy": True, "terms_accepted": True,
    })
    assert "display_name" in response.json()
    assert not get_user_model().objects.exists()
