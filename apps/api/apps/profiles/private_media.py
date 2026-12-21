"""Private listing files. Resolve only after the caller has checked access."""
import hashlib
import logging
import os
from pathlib import Path
from tempfile import TemporaryFile

from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.http import Http404
from rest_framework.exceptions import APIException

MODELS = ("profiles.ProfilePhoto", "profiles.ProfileVideo", "locations.AgencyPhoto", "locations.AgencyRosterMedia")
logger = logging.getLogger(__name__)


class MediaUnavailable(APIException):
    status_code = 503
    default_detail = "Media storage is unavailable. Please try again later."


def check_storage():
    if settings.PRIVATE_MEDIA_ROOT:
        with TemporaryFile(dir=settings.PRIVATE_MEDIA_ROOT) as probe:
            probe.write(b"ok")
            probe.seek(0)
            if probe.read() != b"ok":
                raise OSError("Media volume unavailable")


def media_path(item):
    key = item.pk.hex
    return Path(settings.PRIVATE_MEDIA_ROOT) / item._meta.model_name / key[:2] / key


def create_upload(model, *, data, **fields):
    # Local non-Compose development and unit tests can still use inline storage.
    if not settings.PRIVATE_MEDIA_ROOT:
        return model.objects.create(data=data, **fields)
    item = model(data=b"", media_digest=hashlib.sha256(data).hexdigest(), **fields)
    path = media_path(item)
    created = False
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as stream:
            created = True
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        item.save(force_insert=True)
    except Exception as exc:
        if created:
            path.unlink(missing_ok=True)
        if isinstance(exc, OSError):
            raise MediaUnavailable() from exc
        raise
    return item


def stored_bytes(item):
    """Internal use only, before scan checks or during integrity verification."""
    if item.media_digest is None:
        return bytes(item.data)
    if not settings.PRIVATE_MEDIA_ROOT:
        raise Http404
    try:
        with media_path(item).open("rb") as stream:
            data = stream.read(8 * 1024 * 1024 + 1)
    except OSError:
        logger.error("Missing private media %s", item.pk)
        raise Http404 from None
    if hashlib.sha256(data).hexdigest() != item.media_digest:
        logger.error("Media integrity check failed for %s", item.pk)
        raise Http404
    return data


def read_media(item):
    from .models import MediaScan
    from .scanning import identity

    data = stored_bytes(item)
    scan = MediaScan.objects.filter(**identity(item)).values_list("state", "digest").first()
    if (scan or settings.MEDIA_SCAN_REQUIRED) and scan != ("clean", hashlib.sha256(data).hexdigest()):
        raise Http404
    return data


def quarantine(sender, instance, created, using, raw, **kwargs):
    if not settings.MEDIA_SCAN_REQUIRED or raw or not created:
        return
    from django.utils import timezone

    from .models import MediaScan
    from .scanning import identity, scan_one

    MediaScan.objects.create(**identity(instance), retry_at=timezone.now())
    # Commit the private row first. The scheduled job also picks up interrupted scans.
    pk = instance.pk
    transaction.on_commit(lambda: scan_one(sender, pk), using=using, robust=True)


def schedule_delete(sender, instance, using, **kwargs):
    from .models import MediaScan
    from .scanning import identity

    MediaScan.objects.using(using).filter(**identity(instance)).delete()
    if settings.PRIVATE_MEDIA_ROOT and ("media_digest" in instance.get_deferred_fields() or instance.media_digest):
        path = media_path(instance)
        transaction.on_commit(lambda: path.unlink(missing_ok=True), using=using, robust=True)


def register_cleanup():
    for model in MODELS:
        post_save.connect(quarantine, sender=model, dispatch_uid="quarantine." + model)
        post_delete.connect(schedule_delete, sender=model, dispatch_uid="cleanup." + model)
