from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client

from apps.accounts.models import OwnerBootstrap
from config.staff_access import LEGACY_STAFF_SESSION, STAFF_SESSION

PASSWORD = "Cobalt-moth-prelude-4051"


@pytest.mark.django_db
def test_owner_and_member_realms_are_independent(settings):
    from django.urls import include, path

    from config.urls import urlpatterns

    settings.ROOT_URLCONF = tuple([*urlpatterns, path("", include("config.owner_urls"))])
    settings.ADMIN_EMAIL_DOMAINS = {"example.test"}
    users = get_user_model().objects
    owner = users.create_superuser("owner@example.test", PASSWORD)
    member = users.create_user("member@example.test", PASSWORD)
    browser = Client(enforce_csrf_checks=True)
    session_url = "/api/v1/auth/session/"
    sign_in = "/api/v1/auth/login/"

    def member_post(client, url, data=None):
        token = client.get(session_url).json()["csrf_token"]
        return client.post(url, data or {}, content_type="application/json", headers={"X-CSRFToken": token})

    assert browser.get("/admin/session/").json() == {"signed_in": False}
    assert member_post(browser, sign_in, {"email": member.email, "password": PASSWORD}).status_code == 200
    member_cookie = browser.cookies[settings.SESSION_COOKIE_NAME].value
    assert browser.get("/admin/").status_code == 302
    assert member_post(browser, sign_in, {"email": owner.email, "password": PASSWORD}).status_code == 400
    browser.get("/admin/login/")
    owner_login = browser.post("/admin/login/", {
        "username": owner.email, "password": PASSWORD, "next": "/dashboard",
        "csrfmiddlewaretoken": browser.cookies[settings.OWNER_CSRF_COOKIE_NAME].value,
    })
    assert owner_login.url == "/admin/"
    assert owner_login.cookies[settings.OWNER_SESSION_COOKIE_NAME]["path"] == "/admin/"
    assert owner_login.cookies[settings.OWNER_CSRF_COOKIE_NAME]["path"] == "/admin/"
    assert settings.SESSION_COOKIE_NAME not in owner_login.cookies
    assert browser.cookies[settings.SESSION_COOKIE_NAME].value == member_cookie
    assert browser.get(session_url).json()["account"]["email"] == member.email
    assert browser.get("/admin/session/").json() == {"signed_in": True}
    assert "no-store" in browser.get("/admin/session/")["Cache-Control"]

    owner_only = Client(enforce_csrf_checks=True)
    owner_only.cookies[settings.OWNER_SESSION_COOKIE_NAME] = browser.cookies[settings.OWNER_SESSION_COOKIE_NAME].value
    assert owner_only.get(session_url).json()["account"] is None
    for path_info in (
        "/api/v1/profile/me/", "/api/v1/profile/me/photos/", "/api/v1/profile/me/videos/",
        "/api/v1/auth/onboarding/", "/api/v1/billing/me/receipts/", "/api/v1/billing/me/preferences/",
        "/api/v1/agency-workspace/", "/api/v1/notifications/", "/api/v1/announcements/?audience=dashboard",
    ):
        assert owner_only.get(path_info).status_code == 403
    assert member_post(owner_only, "/api/v1/auth/password/forgot/", {"email": owner.email}).status_code == 204
    assert not mail.outbox
    assert member_post(owner_only, "/api/v1/auth/password/reset/", {
        "uid": str(owner.pk), "token": default_token_generator.make_token(owner), "password": "Member-reset-130405",
    }).status_code == 400

    # A session identifier in the wrong cookie cannot authenticate the other workspace.
    wrong_cookie = Client()
    wrong_cookie.cookies[settings.SESSION_COOKIE_NAME] = owner_only.cookies[settings.OWNER_SESSION_COOKIE_NAME].value
    legacy_hint = wrong_cookie.get(session_url).json()
    assert legacy_hint["account"] is None and legacy_hint["owner_sign_in_required"]
    wrong_cookie.cookies[settings.OWNER_SESSION_COOKIE_NAME] = member_cookie
    assert wrong_cookie.get("/admin/session/").json() == {"signed_in": False}

    legacy_console = Client()
    legacy_console.force_login(owner)
    legacy_session = legacy_console.session
    legacy_session[LEGACY_STAFF_SESSION] = str(owner.pk)
    legacy_session.save()
    legacy_console.cookies[settings.OWNER_SESSION_COOKIE_NAME] = legacy_session.session_key
    assert legacy_console.get("/api/v1/profile/me/").status_code == 403
    assert legacy_console.get(session_url).json()["owner_sign_in_required"]
    assert legacy_console.get("/admin/session/").json() == {"signed_in": False}

    assert member_post(browser, "/api/v1/auth/logout/").status_code == 204
    assert browser.get("/admin/session/").json() == {"signed_in": True}
    browser.get("/admin/login/")
    assert browser.post("/admin/logout/", {
        "csrfmiddlewaretoken": browser.cookies[settings.OWNER_CSRF_COOKIE_NAME].value,
    }).status_code == 302
    assert browser.get("/admin/session/").json() == {"signed_in": False}


@pytest.mark.django_db
def test_owner_console_requires_approved_domain_and_console_login(settings):
    settings.ROOT_URLCONF = "config.owner_urls"
    settings.ADMIN_EMAIL_DOMAINS = {"example.test"}
    users = get_user_model().objects
    approved = users.create_superuser("owner@example.test", PASSWORD)
    users.create_superuser("owner@other.test", PASSWORD)
    users.create_user("operator@example.test", PASSWORD, is_staff=True)
    client = Client(enforce_csrf_checks=True)
    login = "/admin/login/"
    page = client.get(login)
    assert page.status_code == 200
    assert "example.test" not in page.content.decode()
    csrf = client.cookies["owner_csrftoken"].value
    rejected = client.post(
        login,
        {
            "username": "unknown@other.test",
            "password": PASSWORD,
            "csrfmiddlewaretoken": "not-a-valid-token",
        },
    )
    rejected_body = rejected.content.decode()
    assert rejected.status_code == 200
    assert "Wrong email or password." in rejected_body
    assert "CSRF" not in rejected_body
    assert "example.test" not in rejected_body
    for email in ("owner@other.test", "operator@example.test", "unknown@example.test"):
        response = client.post(
            login,
            {"username": email, "password": PASSWORD, "csrfmiddlewaretoken": csrf},
        )
        assert response.status_code == 200
        body = response.content.decode()
        assert "Wrong email or password." in body
        assert "Forbidden" not in body
        assert STAFF_SESSION not in client.session
    assert client.login(email=approved.email, password=PASSWORD)
    assert client.get("/admin/").status_code == 302
    client.get(login)
    response = client.post(
        login,
        {
            "username": approved.email.upper(),
            "password": PASSWORD,
            "csrfmiddlewaretoken": client.cookies["owner_csrftoken"].value,
        },
    )
    assert response.status_code == 302
    assert client.get("/admin/session/").json() == {"signed_in": True}
    overview = client.get("/admin/").content
    assert b"owner-module-grid" in overview
    assert b"overview-board" in overview
    assert b'id="overview-month"' in overview
    assert b"Recent subscriptions" in overview
    assert b"Refunded" not in overview
    assert b"Announcements" in overview
    assert b"Notifications" in overview
    assert client.get("/admin/accounts/user/").status_code == 200
    client.get("/admin/login/")
    signed_out = client.post(
        "/admin/logout/",
        {"csrfmiddlewaretoken": client.cookies["owner_csrftoken"].value},
    )
    assert signed_out.status_code == 302
    assert signed_out.url.endswith("/admin/login/")
    sign_in = client.get(signed_out.url).content.decode()
    assert "Console sign-in" in sign_in
    assert "You have signed out." in sign_in
    assert "quality time" not in sign_in
    assert "You have signed out." not in client.get("/admin/login/").content.decode()
    settings.ADMIN_EMAIL_DOMAINS = set()
    assert client.get("/admin/").status_code == 302


@pytest.mark.django_db
def test_owner_invitation_is_required_bound_to_email_and_single_use(settings):
    settings.ROOT_URLCONF = "config.owner_urls"
    settings.ADMIN_EMAIL_DOMAINS = {"example.test"}
    with pytest.raises(CommandError):
        call_command("invite_owner", "invalid-email")
    with pytest.raises(CommandError):
        call_command("invite_owner", "invited@other.test")
    email = "invited@example.test"
    settings.ADMIN_INVITE_EMAILS = {email}
    output = StringIO()
    call_command("invite_owner", email, stdout=output)
    code = output.getvalue().splitlines()[-1]
    owner = get_user_model().objects.get(email=email)
    assert (
        owner.is_superuser and not owner.is_active and not owner.has_usable_password()
    )
    client = Client(enforce_csrf_checks=True)
    signup = "/admin/signup/"
    assert client.get(signup).status_code == 200
    fields = {
        "email": email,
        "invitation": code,
        "password": PASSWORD,
        "confirmation": PASSWORD,
    }
    assert client.post(signup, fields).status_code == 403
    fields["csrfmiddlewaretoken"] = client.cookies["owner_csrftoken"].value
    for bad_fields in ({"invitation": "invalid"}, {"email": "someone@example.test"}):
        assert (
            b"could not be verified"
            in client.post(signup, {**fields, **bad_fields}).content
        )
    assert client.post(signup, fields).status_code == 302
    owner.refresh_from_db()
    assert owner.is_active and owner.check_password(PASSWORD)
    assert b"could not be verified" in client.post(signup, fields).content


@pytest.mark.django_db
def test_local_first_owner_setup_closes_and_owner_can_email_invitations(settings):
    settings.ROOT_URLCONF = "config.owner_urls"
    settings.ADMIN_BOOTSTRAP_ENABLED = True
    settings.ADMIN_BOOTSTRAP_EMAIL = "first@any-domain.test"
    settings.ADMIN_EMAIL_DOMAINS = {"any-domain.test"}
    settings.EMAIL_HOST = "mail.example.test"
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    client = Client(enforce_csrf_checks=True, headers={"host": "localhost"})
    signup = "/admin/signup/"
    login = "/admin/login/"
    invite = "/admin/invite/"
    assert client.get(invite).status_code == 302
    assert b"Create account" in client.get(login).content
    assert b"first@any-domain.test" in client.get(signup).content
    fields = {
        "email": "first@any-domain.test",
        "password": PASSWORD,
        "confirmation": PASSWORD,
        "csrfmiddlewaretoken": client.cookies["owner_csrftoken"].value,
    }
    assert client.post(signup, {**fields, "email": "someone@any-domain.test"}).status_code == 200
    assert client.post(signup, fields).status_code == 302
    assert OwnerBootstrap.objects.get(pk=1).claimed_at
    assert b"Invitation code" in client.get(signup).content
    assert (
        client.post(signup, {**fields, "email": "second@any-domain.test"}).status_code
        == 200
    )
    assert get_user_model().objects.filter(is_superuser=True).count() == 1
    assert (
        client.post(
            login,
            {
                "username": fields["email"],
                "password": PASSWORD,
                "csrfmiddlewaretoken": client.cookies["owner_csrftoken"].value,
            },
        ).status_code
        == 302
    )
    email = "second@any-domain.test"
    settings.ADMIN_INVITE_EMAILS = {email}
    response = client.post(
        invite,
        {
            "email": email,
            "send_email": "on",
            "csrfmiddlewaretoken": client.cookies["owner_csrftoken"].value,
        },
    )
    assert response.status_code == 200
    assert response.context["invitation_code"] in mail.outbox[0].body
    assert mail.outbox[0].to == [email]
    assert "no-store" in response["Cache-Control"]
    assert not get_user_model().objects.get(email=email).is_active
