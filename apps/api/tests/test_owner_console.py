from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client

from apps.accounts.models import OwnerBootstrap
from config.staff_access import STAFF_SESSION

PASSWORD = "Cobalt-moth-prelude-4051"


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
    csrf = client.cookies["csrftoken"].value
    assert (
        client.post(
            login, {"username": approved.email, "password": PASSWORD}
        ).status_code
        == 403
    )
    for email in ("owner@other.test", "operator@example.test", "unknown@example.test"):
        response = client.post(
            login,
            {"username": email, "password": PASSWORD, "csrfmiddlewaretoken": csrf},
        )
        assert response.status_code == 200
        assert "Sign-in failed" in response.content.decode()
        assert STAFF_SESSION not in client.session
    assert client.login(email=approved.email, password=PASSWORD)
    assert client.get("/admin/").status_code == 302
    client.get(login)
    response = client.post(
        login,
        {
            "username": approved.email.upper(),
            "password": PASSWORD,
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        },
    )
    assert response.status_code == 302
    assert client.session[STAFF_SESSION] == str(approved.pk)
    overview = client.get("/admin/").content
    assert b"owner-module-grid" in overview
    assert b"overview-board" in overview
    assert b'id="overview-month"' in overview
    assert b"Recent subscriptions" in overview
    assert b"Refunded" not in overview
    assert b"Announcements" in overview
    assert b"Notifications" in overview
    assert client.get("/admin/accounts/user/").status_code == 200
    settings.ADMIN_EMAIL_DOMAINS = set()
    assert client.get("/admin/").status_code == 302


@pytest.mark.django_db
def test_owner_invitation_is_required_bound_to_email_and_single_use(settings):
    settings.ROOT_URLCONF = "config.owner_urls"
    settings.ADMIN_EMAIL_DOMAINS = {"example.test"}
    with pytest.raises(CommandError):
        call_command("invite_owner", "invalid-email")
    email = "invited@other.test"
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
    fields["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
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
    settings.ADMIN_BOOTSTRAP_EMAIL = "preferred@example.test"
    settings.ADMIN_EMAIL_DOMAINS = set()
    settings.EMAIL_HOST = "mail.example.test"
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    client = Client(enforce_csrf_checks=True, headers={"host": "localhost"})
    signup = "/admin/signup/"
    login = "/admin/login/"
    invite = "/admin/invite/"
    assert client.get(invite).status_code == 302
    assert b"Create account" in client.get(login).content
    assert b"preferred@example.test" in client.get(signup).content
    fields = {
        "email": "first@any-domain.test",
        "password": PASSWORD,
        "confirmation": PASSWORD,
        "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
    }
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
                "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
            },
        ).status_code
        == 302
    )
    email = "second@any-domain.test"
    response = client.post(
        invite,
        {
            "email": email,
            "send_email": "on",
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        },
    )
    assert response.status_code == 200
    assert response.context["invitation_code"] in mail.outbox[0].body
    assert mail.outbox[0].to == [email]
    assert "no-store" in response["Cache-Control"]
    assert not get_user_model().objects.get(email=email).is_active
