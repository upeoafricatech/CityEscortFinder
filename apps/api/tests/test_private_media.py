import shutil
import subprocess

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.profiles.models import Profile, ProfilePhoto
from apps.profiles.photos import clean_photo
from apps.profiles.private_media import (
    MediaUnavailable,
    create_upload,
    media_path,
    read_media,
)
from apps.profiles.videos import validate_video


@pytest.mark.django_db
def test_private_storage(settings, tmp_path, django_capture_on_commit_callbacks):
    settings.PRIVATE_MEDIA_ROOT = str(tmp_path)
    profile = Profile.objects.create(owner=User.objects.create_user("test@example.test"))
    fields = dict(profile=profile, kind="portfolio", consented_at=timezone.now())
    legacy = ProfilePhoto.objects.create(**fields, data=b"legacy")
    assert read_media(legacy) == b"legacy"
    photo = create_upload(ProfilePhoto, **fields, data=b"validated")
    photo.refresh_from_db()
    path = media_path(photo)
    assert photo.status == "pending" and not photo.data and read_media(photo) == b"validated"
    call_command("check_private_media")
    path.write_bytes(b"changed")
    with pytest.raises(CommandError):
        call_command("check_private_media")
    with pytest.raises(Http404):
        read_media(photo)
    with django_capture_on_commit_callbacks(execute=True):
        photo.delete()
        assert path.exists()
    assert not path.exists()
    settings.PRIVATE_MEDIA_ROOT = str(tmp_path / "blocked")
    (tmp_path / "blocked").touch()
    with pytest.raises(MediaUnavailable):
        create_upload(ProfilePhoto, **fields, data=b"sample")
    assert ProfilePhoto.objects.count() == 1


def test_reject_invalid_media():
    with pytest.raises(ValidationError):
        clean_photo(b"not an image", False)
    with pytest.raises(ValidationError):
        validate_video(b"not a video")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg needed for real transcode")
def test_transcode_and_strip_metadata(tmp_path):
    for name in ("photo.png", "video.mp4"):
        path = tmp_path / name
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=navy:s=96x64:d=0.25",
                        "-threads", "1", "-metadata", "title=private-marker",
                        *(["-frames:v", "1"] if name.endswith("png") else ["-c:v", "libx264"]), str(path)],
                       check=True, timeout=12)
        source = path.read_bytes()
        if name.endswith("png"):
            assert clean_photo(source, True)[8:12] == b"WEBP"
        else:
            assert b"private-marker" in source
            result = validate_video(source)
            assert result[4:8] == b"ftyp" and b"private-marker" not in result

def test_signatures_and_scanner_errors(settings, monkeypatch):
    from datetime import timedelta

    from apps.profiles import scanning

    settings.MEDIA_SCAN_REQUIRED = True
    for value in ("invalid", "ClamAV 1.5/11/" + (timezone.now()-timedelta(days=4)).strftime("%a %b %d %H:%M:%S %Y")):
        monkeypatch.setattr(scanning, "command", lambda *args, version=value: version)
        with pytest.raises(scanning.ScannerUnavailable):
            scanning.check_source(b"sample")
    monkeypatch.setattr(scanning, "version", lambda: ("fixture", timezone.now()))
    monkeypatch.setattr(scanning, "command", lambda *_: "stream: limits exceeded ERROR")
    with pytest.raises(scanning.ScannerUnavailable):
        scanning.check_source(b"sample")
    monkeypatch.setattr(scanning, "command", lambda *_: "stream: Test FOUND")
    with pytest.raises(ValidationError):
        scanning.check_source(b"sample")
    settings.MEDIA_SCANNER_HOST = "fixture"
    monkeypatch.undo()
    settings.MEDIA_SCANNER_HOST = "fixture"
    monkeypatch.setattr(scanning.socket, "create_connection", lambda *_a, **_kw: (_ for _ in ()).throw(TimeoutError()))
    with pytest.raises(scanning.ScannerUnavailable):
        scanning.command(b"VERSION")


@pytest.mark.django_db
def test_quarantine_and_missing_file_recovery(settings, tmp_path, monkeypatch, django_capture_on_commit_callbacks):
    from apps.accounts.management.commands.recover_private_media import recover
    from apps.locations.models import (
        AgencyPhoto,
        AgencyRosterEntry,
        AgencyRosterMedia,
        City,
        Country,
        MassageAgency,
        Region,
    )
    from apps.profiles import scanning
    from apps.profiles.models import MediaScan, ProfileVideo

    settings.PRIVATE_MEDIA_ROOT = str(tmp_path)
    settings.MEDIA_SCAN_REQUIRED = True
    user = User.objects.create_user("test@example.test")
    profile = Profile.objects.create(owner=user)
    country = Country.objects.create(code="KE", name="Kenya", currency="KES")
    city = City.objects.create(region=Region.objects.create(country=country, name="Coast"), name="Mombasa")
    agency = MassageAgency.objects.create(city=city, name="Fixture")
    now = timezone.now()
    entry = AgencyRosterEntry.objects.create(agency=agency, display_name="Test", contact_phone="123",
                                             contact_source="agency", permission_at=now, status="review")
    state = "clean"
    def scanner(data):
        if state == "error":
            raise scanning.ScannerUnavailable()
        return state, "fixture", now
    monkeypatch.setattr(scanning, "inspect_bytes", scanner)
    monkeypatch.setattr("apps.accounts.management.commands.recover_private_media.inspect_bytes", scanner)
    for model, fields in [
        (ProfilePhoto, dict(profile=profile, kind="main", consented_at=now)),
        (ProfileVideo, dict(profile=profile, title="Video", consented_at=now)),
        (AgencyPhoto, dict(agency=agency, cover=True)),
        (AgencyRosterMedia, dict(entry=entry, kind="video", consented_at=now)),
    ]:
        state = "error"
        with django_capture_on_commit_callbacks(execute=True):
            item = create_upload(model, data=b"approved bytes", **fields)
            with pytest.raises(Http404):
                read_media(item)
        assert not scanning.cleared(model.objects.all()).exists()
        scan = MediaScan.objects.get(object_id=item.pk)
        assert scan.state == "error" and scan.retry_at
        state = "clean"
        MediaScan.objects.filter(pk=scan.pk).update(retry_at=now)
        scanning.retry_batch()
        assert read_media(item) == b"approved bytes" and item.status == "pending"
        assert scanning.cleared(model.objects.all()).exists()
        path = media_path(item)
        with pytest.raises(CommandError):
            recover(model, item.pk, b"approved bytes")
        path.unlink()
        with pytest.raises(CommandError):
            recover(model, item.pk, b"wrong")
        state = "blocked"
        with pytest.raises(CommandError):
            recover(model, item.pk, b"approved bytes")
        assert not path.exists()
        state = "clean"
        recover(model, item.pk, b"approved bytes")
        item.refresh_from_db()
        assert read_media(item) == b"approved bytes" and item.status == "pending"
        item.status = "approved"
        item.save(update_fields=["status"])
        path.unlink()
        recover(model, item.pk, b"approved bytes")
        item.refresh_from_db()
        assert item.status == "approved"
        if model is AgencyRosterMedia:
            from apps.locations.roster_media import accept_replacement

            state = "error"
            with django_capture_on_commit_callbacks(execute=True):
                replacement = create_upload(model, data=b"candidate", replaces=item, **fields)
            with pytest.raises(Http404):
                accept_replacement(replacement)
            assert read_media(model.objects.get(pk=item.pk)) == b"approved bytes"
            with django_capture_on_commit_callbacks(execute=True):
                replacement.delete()
        state = "blocked"
        assert scanning.scan_one(model, item.pk, force=True) == "blocked"
        settings.MEDIA_SCAN_REQUIRED = False
        assert not scanning.cleared(model.objects.all()).exists()
        with pytest.raises(Http404):
            read_media(item)
        settings.MEDIA_SCAN_REQUIRED = True
        state = "error"
        assert scanning.scan_one(model, item.pk, force=True) == "blocked"
        with pytest.raises(Http404):
            read_media(item)
        with django_capture_on_commit_callbacks(execute=True):
            item.delete()
        assert not path.exists() and not MediaScan.objects.filter(pk=scan.pk).exists()


@pytest.mark.django_db
def test_legacy_inline_scan(settings, monkeypatch):
    from apps.profiles import scanning

    profile = Profile.objects.create(owner=User.objects.create_user("test@example.test"))
    legacy = ProfilePhoto.objects.create(profile=profile, kind="main", consented_at=timezone.now(),
                                         data=b"original", status="approved")
    settings.MEDIA_SCAN_REQUIRED = True
    monkeypatch.setattr(scanning, "version", lambda: ("fixture", timezone.now()))
    monkeypatch.setattr(scanning, "command", lambda *_: "stream: OK")
    with pytest.raises(Http404):
        read_media(legacy)
    call_command("scan_private_media", pending=True)
    assert read_media(legacy) == b"original"
    legacy.data = b"changed"
    with pytest.raises(Http404):
        read_media(legacy)


@pytest.mark.django_db
def test_upload_budgets(settings, monkeypatch):
    from django.core.cache import cache
    from rest_framework.test import APIClient

    settings.UPLOAD_LIMITS = {"photo": (2, 3), "video": (1, 2)}
    client = APIClient()
    photos = "/api/v1/profile/me/photos/"
    videos = "/api/v1/profile/me/videos/"
    gallery = "/api/v1/agency-workspace/gallery/"
    roster = "/api/v1/agency-workspace/999/"
    client.force_authenticate(User.objects.create_user("test@example.test"))
    for _ in range(5):
        assert client.get(photos).status_code != 429
        assert client.get(videos).status_code != 429
    assert client.post(photos).status_code in (400, 403, 404)
    assert client.post(gallery).status_code in (400, 403, 404)
    blocked = client.post(roster + "photos/", REMOTE_ADDR="192.0.2.3")
    assert blocked.status_code == 429 and "account" in blocked.json()["detail"]
    assert 1 <= int(blocked["Retry-After"]) <= 3600
    assert client.post(videos).status_code in (400, 403, 404)
    assert client.post(roster + "videos/").status_code == 429
    assert client.get(photos).status_code != 429
    client.force_authenticate(User.objects.create_user("other@example.test"))
    assert client.post(roster + "photos/").status_code in (400, 403, 404)
    blocked = client.post(photos, HTTP_X_FORWARDED_FOR="192.0.2.2")
    assert blocked.status_code == 429 and "network" in blocked.json()["detail"]

    def outage(*args, **kwargs):
        raise ConnectionError
    monkeypatch.setattr(cache, "incr", outage)
    assert client.post(videos).status_code == 503


@pytest.mark.django_db
def test_private_console_headers(client):
    response = client.get("/admin/login/")
    assert response["Referrer-Policy"] == "no-referrer"
    assert "no-store" in response["Cache-Control"]
    assert "frame-ancestors 'none'" in response["Content-Security-Policy"]
    assert "camera=()" in response["Permissions-Policy"]
