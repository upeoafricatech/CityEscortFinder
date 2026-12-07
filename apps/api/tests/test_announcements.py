import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import clear_url_caches

from apps.announcements.models import Announcement
from config.staff_access import STAFF_SESSION


@pytest.mark.django_db
def test_published_announcements_split_between_site_and_dashboards(client):
    Announcement.objects.create(
        title="Member hours",
        message="Dashboards stay open while a listing is in review.",
        show_on_dashboards=True,
        published=True,
    )
    Announcement.objects.create(
        title="Public notice",
        message="The directory is for adults.",
        link="https://example.test/safety",
        link_label="Safety",
        show_on_dashboards=False,
        show_on_site=True,
        published=True,
    )
    Announcement.objects.create(
        title="Draft",
        message="Not sent yet.",
        published=False,
    )
    owner = get_user_model().objects.create_superuser(
        "announcement-owner@example.test", "unused-password"
    )
    Announcement.objects.create(
        title="Owner note",
        message="Sent by the console owner.",
        show_on_dashboards=True,
        published=True,
        created_by=owner,
    )
    site = client.get("/api/v1/announcements/?audience=site")
    assert client.get("/api/v1/announcements/?audience=dashboard").status_code == 403
    client.force_login(get_user_model().objects.create_user("announcement-reader@example.test"))
    dashboards = client.get("/api/v1/announcements/?audience=dashboard")
    assert site.status_code == 200 and dashboards.status_code == 200
    assert [item["title"] for item in site.json()] == ["Public notice"]
    assert site.json()[0]["link"] == "https://example.test/safety"
    assert {item["title"] for item in dashboards.json()} == {"Owner note", "Member hours"}
    assert "no-store" in dashboards["Cache-Control"]
    client.force_login(owner)
    owner_feed = client.get("/api/v1/announcements/?audience=dashboard")
    assert owner_feed.status_code == 403
    assert client.get("/api/v1/announcements/").json() == []
    draft = Announcement(
        title="Nowhere",
        message="No destination",
        show_on_dashboards=False,
        show_on_site=False,
        published=True,
    )
    with pytest.raises(ValidationError):
        draft.full_clean()


@pytest.mark.django_db
def test_owner_announcement_list_marks_the_latest_row(settings):
    settings.ROOT_URLCONF = "config.owner_urls"
    settings.DEBUG = True
    settings.ADMIN_EMAIL_DOMAINS = {"example.test"}
    clear_url_caches()
    owner = get_user_model().objects.create_superuser(
        "board@example.test", "unused-password"
    )
    Announcement.objects.create(
        title="Waiting note",
        message="Not sent yet.",
        show_on_dashboards=True,
        published=False,
    )
    live = Announcement.objects.create(
        title="Sent note",
        message="Already on dashboards.",
        show_on_dashboards=True,
        published=True,
    )
    blocked = Announcement.objects.create(
        title="No destination",
        message="Cannot go live.",
        show_on_dashboards=False,
        show_on_site=False,
        published=False,
    )
    client = Client()
    client.force_login(owner)
    session = client.session
    session[STAFF_SESSION] = str(owner.pk)
    session.save()
    client.cookies[settings.OWNER_SESSION_COOKIE_NAME] = session.session_key
    del client.cookies[settings.SESSION_COOKIE_NAME]
    page = client.get("/admin/announcements/announcement/")
    body = page.content.decode()
    assert page.status_code == 200
    assert "changelist-filter" not in body
    assert "changelist-search" not in body
    assert "announcement-section-title" not in body
    assert "New announcement" in body
    assert "Waiting note" in body and "Sent note" in body and "No destination" in body
    assert body.count("announcement-new-mark") == 1
    assert "announcement-new-mark" in body.split("No destination", 1)[1][:180]
    assert 'id="announcement-delete"' in body and "data-delete-announcement" in body
    editor = client.get("/admin/announcements/announcement/add/").content.decode()
    assert "Save and publish" in editor and "deletelink" not in editor
    assert "checked" in editor.split('id="id_published"', 1)[1][:80]
    change = client.get(f"/admin/announcements/announcement/{live.pk}/change/").content.decode()
    assert "Save and publish" in change and "deletelink" not in change
    published = client.post(
        f"/admin/announcements/announcement/{live.pk}/publish/",
        {"published": "0"},
    )
    assert published.status_code == 302
    live.refresh_from_db()
    assert live.published is False
    refused = client.post(
        f"/admin/announcements/announcement/{blocked.pk}/publish/",
        {"published": "1"},
    )
    assert refused.status_code == 302
    assert refused.url.endswith(f"/admin/announcements/announcement/{blocked.pk}/change/")
    blocked.refresh_from_db()
    assert blocked.published is False
