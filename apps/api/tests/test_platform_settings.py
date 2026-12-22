from io import BytesIO
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from PIL import Image

from apps.accounts.models import ApprovedStaffEmail, User
from config.staff_access import invitation_tokens, issue_owner_invitation, pending_owner


@pytest.mark.django_db
def test_work_domains_at_issue_and_acceptance(settings):
    settings.ADMIN_EMAIL_DOMAINS = {"company.test", "gmail.com"}
    for email in ("someone@gmail.com", "admin@other.test", "admin@company.test.other.test", "admin@company.test"):
        with pytest.raises(ValidationError):
            issue_owner_invitation(email)
    approval = ApprovedStaffEmail.objects.create(email="admin@company.test")
    _, code = issue_owner_invitation("Admin@COMPANY.TEST").split(":")
    person = User.objects.get(email="admin@company.test")
    assert pending_owner(person)
    assert invitation_tokens.check_token(person, code)
    approval.delete()
    assert not pending_owner(person)
    ApprovedStaffEmail.objects.create(email="admin@company.test")
    assert not invitation_tokens.check_token(person, code)
    settings.ADMIN_EMAIL_DOMAINS = set()
    assert not pending_owner(person)


@pytest.mark.django_db
def test_settings_edits_and_public_projection(settings):
    from django.urls import include, path

    from config.urls import urlpatterns

    settings.ROOT_URLCONF = tuple([*urlpatterns, path("", include("config.owner_urls"))])
    client = Client()
    url = "/admin/settings/appearance/"
    assert client.get(url).status_code == 302
    User.objects.create_superuser("owner@example.test", "Fixture-temp-387", console_access_granted=True)
    assert client.post("/admin/login/", {"username":"owner@example.test","password":"Fixture-temp-387"}).status_code == 302
    assert b"Settings sections" in client.get(url).content
    messaging = "/admin/settings/messaging/"
    with override_settings(PRIVATE_STAGING=True), patch("config.platform_settings.get_connection") as connect:
        page = client.get(messaging).content
        assert b"temporary inbox only" in page and b"Test SMTP connection" not in page
        assert b"SMTP is disabled" in client.post(messaging, {"check": "smtp"}).content
        connect.assert_not_called()
    with override_settings(EMAIL_HOST="relay.invalid"), patch("config.platform_settings.get_connection") as connect:
        assert b"Test SMTP connection" in client.get(messaging).content
        assert b"SMTP connection opened" in client.post(messaging, {"check": "smtp"}).content
        connect.assert_called_once_with(timeout=6)
        connect.return_value.__enter__.return_value.send_messages.assert_not_called()
        connect.side_effect = OSError("sensitive failure details")
        page = client.post(messaging, {"check": "smtp"}).content
        assert b"SMTP connection failed" in page and b"sensitive failure details" not in page
    html = client.get(url).content
    for asset_path in (b"/brand-mark.png", b"/favicon.png", b"/icon-512.png"):
        assert b'href="' + asset_path + b'"' in html and b'src="' + asset_path + b'"' in html
    img = BytesIO()
    Image.new("RGB", (4, 4)).save(img, "PNG")
    assert client.post(url, {"brand_name":"Example Directory","short_name":"Example","primary_color":"#133452","logo":SimpleUploadedFile("test.png",img.getvalue())}).status_code == 302
    assert client.post("/admin/settings/measurement/", {"verification":"test-token","analytics_property":"123456"}).status_code == 302
    assert client.post(url, {"primary_color":"bad"}).status_code == 200
    public = Client().get("/api/v1/brand/").json()
    assert public == {"operator":"","privacyEmail":"","name":"Example Directory","shortName":"Example","tagline":"","description":"","app_icon":"",
                      "primary":"#133452", "logo":"/api/v1/brand/logo/", "favicon":"", "verification":"test-token",
                      "darkAccent":"", "supportEmail":"", "measurement":False}
    assert Client().get(public["logo"]).content.startswith(b"\x89PNG")
    assert b'download="logo.png"' in client.get(url).content
    assert client.get("/admin/settings/assets/logo/").content == Client().get(public["logo"]).content
    assert client.post(url, {"remove_logo":"on"}).status_code == 302
    assert b'download="logo.png"' not in client.get(url).content
    assert Client().get(public["logo"]).status_code == 404

    icon = BytesIO()
    Image.new("RGB", (512, 512)).save(icon, "PNG")
    assert client.post(url, {
        "favicon": SimpleUploadedFile("favicon.png", img.getvalue()),
        "app_icon": SimpleUploadedFile("app.png", icon.getvalue()),
    }).status_code == 302
    html = client.get(url).content
    assert b'download="app_icon.png"' in html and b'download="favicon.png"' in html
    manifest = "/admin/manifest.webmanifest"
    icons = client.get(manifest).json()["icons"]
    for spec, size in zip(icons, (192, 512), strict=True):
        assert spec["src"].startswith("/admin/brand/")
        assert Image.open(BytesIO(Client().get(spec["src"]).content)).size == (size, size)
    assert client.post(url, {"remove_app_icon": "on", "remove_favicon": "on"}).status_code == 302
    assert client.get(manifest).json()["icons"][0]["src"] == "/icon-192.png"

    settings.ADMIN_EMAIL_DOMAINS = {"company.test", "gmail.com"}
    access = "/admin/settings/access/"
    assert b"Choose an address" in client.post(access, {"approve":"1", "email":"personal@gmail.com"}).content
    assert client.post(access, {"approve":"1", "email":"Allowed@Company.test"}).status_code == 302
    issue_owner_invitation("allowed@company.test")
    assert client.post(access, {"remove":"allowed@company.test"}).status_code == 302
    assert not pending_owner(User.objects.get(email="allowed@company.test"))
    for section in ("access", "messaging", "measurement", "payments", "operations"):
        assert client.get(f"/admin/settings/{section}/").status_code == 200
    frame = "/api/v1/measurement/pricing/"
    assert Client().get(frame).status_code == 404
    assert client.post("/admin/settings/measurement/", {"tracking_enabled":"on"}).status_code == 200
    assert client.post("/admin/settings/measurement/", {"container":"GTM-TEST01","tracking_enabled":"on"}).status_code == 302
    assert Client().get("/api/v1/brand/").json()["measurement"]
    result = client.post("/admin/settings/measurement/", {"check":"analytics"})
    assert result.status_code == 200 and result.context["feedback"]
    assert result.context["form"]["container"].value() == "GTM-TEST01"
    assert Client().get("/api/v1/brand/").json()["measurement"]
    response = Client().get(frame)
    assert b"directory_page_view" in response.content
    assert response["X-Frame-Options"] == "SAMEORIGIN"
    assert response["Referrer-Policy"] == "no-referrer"
    assert Client().get("/api/v1/measurement/dashboard/").status_code == 404

@pytest.mark.django_db
def test_provider_checks_use_saved_ids_without_changing_settings(settings):
    from unittest.mock import patch

    from apps.accounts.models import PlatformSettings
    from config.settings_connections import check_connection

    record = PlatformSettings(analytics_property="123456", whatsapp_phone_id="1234567")
    settings.GA_REPORT_ACCESS_TOKEN = ""
    assert "OAuth" in check_connection("measurement", record)
    settings.GA_REPORT_ACCESS_TOKEN = "fixture"
    settings.WHATSAPP_ACCESS_TOKEN = "fixture"
    with patch("config.settings_connections.HTTPSConnection") as connector:
        response = connector.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"rows":[{"metricValues":[{"value":"10"},{"value":"17"}]}]}'
        assert "17 sessions" in check_connection("measurement", record)
        response.read.return_value = b'{"data":[{"about":"Example"}]}'
        assert "verified" in check_connection("messaging", record)
        response.status = 401
        assert "401" in check_connection("measurement", record)


@pytest.mark.django_db
@pytest.mark.parametrize("withdraw", [False, True])
def test_invited_recipient_session_after_approval_change(settings, withdraw):
    from django.urls import include, path

    from config.urls import urlpatterns

    settings.ROOT_URLCONF = tuple([*urlpatterns, path("", include("config.owner_urls"))])
    settings.ADMIN_EMAIL_DOMAINS = {"company.test"}
    password = "Local-fixture-884!"
    email = "invitee@company.test"
    User.objects.create_superuser("owner@company.test", password, console_access_granted=True)
    owner = Client()
    owner.post("/admin/login/", {"username": "owner@company.test", "password": password})
    access = "/admin/settings/access/"
    assert owner.post(access, {"approve": "1", "email": email}).status_code == 302
    invitation = owner.post("/admin/invite/", {"email": email, "role": "admin"}).context["invitation_code"]
    if withdraw:
        assert owner.post(access, {"remove": email}).status_code == 302

    recipient = Client()
    activation = {"email": email, "invitation": invitation, "password": password, "confirmation": password}
    response = recipient.post("/admin/signup/", activation)
    if withdraw:
        assert b"could not be verified" in response.content
        owner.post(access, {"approve": "1", "email": email})
        assert b"could not be verified" in recipient.post("/admin/signup/", activation).content
    else:
        assert response.url == "/admin/login/"
    recipient.post("/admin/login/", {"username": email, "password": password})
    assert recipient.get("/admin/session/").json()["signed_in"] is (not withdraw)
    assert recipient.get(access).status_code == (302 if withdraw else 200)
