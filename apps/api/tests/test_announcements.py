import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from apps.announcements.models import Announcement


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
    site = client.get("/api/v1/announcements/?audience=site")
    assert client.get("/api/v1/announcements/?audience=dashboard").status_code == 403
    client.force_login(get_user_model().objects.create_user("announcement-reader@example.test"))
    dashboards = client.get("/api/v1/announcements/?audience=dashboard")
    assert site.status_code == 200 and dashboards.status_code == 200
    assert [item["title"] for item in site.json()] == ["Public notice"]
    assert site.json()[0]["link"] == "https://example.test/safety"
    assert [item["title"] for item in dashboards.json()] == ["Member hours"]
    assert "no-store" in dashboards["Cache-Control"]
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
