import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.activity.models import ActivityEvent
from config.staff_access import issue_owner_invitation


@pytest.fixture
def owners(settings):
    settings.ADMIN_EMAIL_DOMAINS = {"example.test"}
    settings.ROOT_URLCONF = "config.owner_urls"
    password = "Local-team-check-9142"
    actor = User.objects.create_superuser("first@example.test", password, console_access_granted=True)
    colleague = User.objects.create_superuser("second@example.test", password, console_access_granted=True)
    clients = []
    for person in (actor, colleague):
        client = Client()
        assert client.post("/admin/login/", {"username": person.email, "password": password}).status_code == 302
        clients.append(client)
    return actor, colleague, *clients


@pytest.mark.django_db
def test_member_directory_identity_history_and_editor(owners):
    actor, colleague, client, _ = owners
    member = User.objects.create_user("email@example.test", "Only-a-fixture-382", email_verified_at=timezone.now())
    google = User.objects.create_user("google@example.test", google_subject="fixture-subject")
    directory = reverse("admin:accounts_user_changelist")
    detail = reverse("admin:accounts_user_change", args=[member.pk])
    assert Client().get(directory).status_code == 302
    listing = client.get(directory)
    rows = list(listing.context["cl"].result_list)
    assert {row.pk for row in rows} == {member.pk, google.pk}
    for label in (b"Google signup", b"Email and password signup", b"Never signed in", b"Last signed in"):
        assert label in listing.content
    assert client.get(directory, {"q": member.email}).context["cl"].result_count == 1
    content = client.get(detail).content
    assert b"Member access" in content and b"Change password" in content and b"Account history" in content
    assert b"algorithm:" not in content and member.password.encode() not in content
    assert client.post(detail, {"email": "new@example.test", "is_active": "on", "is_staff": "on"}).status_code == 302
    member.refresh_from_db()
    assert member.email == "new@example.test" and member.email_verified_at is None and not member.is_staff
    external = reverse("admin:accounts_user_change", args=[google.pk])
    assert client.get(reverse("admin:auth_user_password_change", args=[google.pk])).status_code == 404
    assert client.post(external, {"email": member.email, "is_active": "on"}).status_code == 302
    google.refresh_from_db()
    assert google.email == "google@example.test"
    staff_edit = reverse("admin:accounts_user_change", args=[colleague.pk])
    assert client.get(staff_edit).url.startswith(reverse("admin:staff-directory"))
    client.post(staff_edit, {"email": member.email})
    assert client.get(reverse("admin:auth_user_password_change", args=[colleague.pk])).status_code == 404
    colleague.refresh_from_db()
    assert colleague.email == "second@example.test" and colleague.is_active
    assert actor.is_superuser

    member_browser = Client()
    member_browser.force_login(member)
    member.refresh_from_db()
    assert timezone.localtime(member.last_login).strftime("%d %b %Y").encode() in client.get(directory).content


@pytest.mark.django_db
def test_staff_access_session_revocation_and_invitation(owners, settings):
    actor, colleague, client, second_client = owners
    directory = reverse("admin:staff-directory")
    member = User.objects.create_user("member@example.test", "Member-fixture-77")
    member_client = Client()
    member_client.force_login(member)
    assert member_client.get(directory).status_code == 302

    def endpoint(person, action):
        return reverse("admin:staff-action", args=[person.pk, action])

    assert client.post(endpoint(actor, "delete")).status_code == 403
    assert client.post(endpoint(member, "suspend")).status_code == 404
    assert b"member@example.test" not in client.get(directory).content
    assert b"ends existing sessions" in client.get(endpoint(colleague, "suspend")).content
    assert second_client.get(directory).status_code == 200
    assert client.post(endpoint(colleague, "suspend")).status_code == 302
    assert ActivityEvent.objects.filter(operation="POST admin:staff-action suspend", actor_key=actor.pk.hex).exists()
    assert b"Suspended" in client.get(directory).content
    assert Client().post("/admin/login/", {"username": colleague.email, "password": "Local-team-check-9142"}).status_code == 200
    assert client.post(endpoint(colleague, "restore")).status_code == 302
    # Even a session left untouched during suspension must reauthenticate.
    assert second_client.get(directory).status_code == 302
    assert second_client.post("/admin/login/", {"username": colleague.email, "password": "Local-team-check-9142"}).status_code == 302
    assert client.post(endpoint(colleague, "delete")).status_code == 302
    assert not User.objects.filter(pk=colleague.pk).exists()
    assert second_client.get(directory).status_code == 302
    email = "invitee@example.test"
    settings.ADMIN_INVITE_EMAILS = {email}
    code = issue_owner_invitation(email)
    invited = User.objects.get(email=email)
    assert b"Invited" in client.get(directory, {"q": email}).content
    assert client.post(endpoint(invited, "restore")).status_code == 403
    assert client.post(endpoint(invited, "revoke")).status_code == 302
    signup = Client().post("/admin/signup/", {
        "email": email, "invitation": code, "password": "Disposable-join-184", "confirmation": "Disposable-join-184",
    })
    assert signup.status_code == 200 and b"could not be verified" in signup.content
