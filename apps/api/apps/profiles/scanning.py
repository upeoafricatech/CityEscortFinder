"""ClamD receives bounded byte streams. It has no application or storage credentials."""
import hashlib
import socket
import struct
import time
from datetime import UTC, datetime, timedelta

from django.apps import apps
from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from .models import ContentReport, MediaScan

FRESH = timedelta(days=3)
LIMIT = 8 * 1024 * 1024


class ScannerUnavailable(APIException):
    status_code = 503
    default_detail = "Upload safety checks are temporarily unavailable. Please try again later."


def command(name, data=None):
    if not settings.MEDIA_SCANNER_HOST:
        raise ScannerUnavailable()
    deadline = time.monotonic() + 8
    try:
        with socket.create_connection((settings.MEDIA_SCANNER_HOST, 3310), timeout=3) as sock:
            sock.sendall(b"z" + name + b"\0")
            if data is not None:
                sock.sendall(struct.pack("!I", len(data)) + data + bytes(4))
            reply = bytearray()
            while len(reply) < 1024:
                sock.settimeout(max(0.01, deadline - time.monotonic()))
                chunk = sock.recv(1024)
                if not chunk or time.monotonic() > deadline:
                    break
                reply.extend(chunk)
                if reply.endswith(b"\0"):
                    return reply[:-1].decode("ascii")
    except (OSError, UnicodeError):
        pass
    raise ScannerUnavailable()


def version():
    value = command(b"VERSION")
    try:
        engine, revision, date = value.split("/")
        stamp = datetime.strptime(date, "%a %b %d %H:%M:%S %Y").replace(tzinfo=UTC)
    except ValueError:
        raise ScannerUnavailable() from None
    if (not engine.startswith("ClamAV ") or not revision.isdigit() or len(value) > 120
            or not timedelta(0) <= timezone.now()-stamp <= FRESH):
        raise ScannerUnavailable()
    return value, stamp


def inspect_bytes(data):
    if not 0 < len(data) <= LIMIT:
        raise ScannerUnavailable()
    signature = version()
    result = command(b"INSTREAM", data)
    if result.startswith("stream: ") and result.endswith(" FOUND"):
        return "blocked", *signature
    if result != "stream: OK":
        raise ScannerUnavailable()
    return "clean", *signature


def check_source(data):
    if settings.MEDIA_SCAN_REQUIRED:
        if inspect_bytes(data)[0] != "clean":
            raise ValidationError("This file did not pass the safety check. Choose another file.")


def cleared(rows):
    scans = MediaScan.objects.filter(model_name=rows.model._meta.model_name, object_id=OuterRef("pk"))
    clean = Exists(scans.filter(state="clean"))
    return rows.exclude(pk__in=ContentReport.held_ids("media_id")).filter(clean if settings.MEDIA_SCAN_REQUIRED else clean | ~Exists(scans))


def identity(item):
    return {"model_name": item._meta.model_name, "object_id": item.pk}


def scan_one(model, pk, *, force=False):
    from .private_media import stored_bytes

    with transaction.atomic():
        item = model.objects.select_for_update().filter(pk=pk).first()
        if not item:
            return "gone"
        scan, _ = MediaScan.objects.select_for_update().get_or_create(**identity(item))
        if not force and scan.state in {"clean", "blocked"}:
            return scan.state
        was_blocked = scan.state == "blocked"
        scan.attempts += 1
        scan.engine = scan.digest = ""
        scan.signature_date = scan.retry_at = None
        try:
            data = stored_bytes(item)
            scan.digest = hashlib.sha256(data).hexdigest()
            scan.state, scan.engine, scan.signature_date = inspect_bytes(data)
        except Http404:
            scan.state = "missing"
        except ScannerUnavailable:
            scan.state = "error"
        if was_blocked and scan.state in {"error", "missing"}:
            return "blocked"
        scan.scanned_at = timezone.now()
        if scan.state in {"error", "missing"} and scan.attempts < 6:
            scan.retry_at = scan.scanned_at + timedelta(minutes=2**scan.attempts)
        scan.save()
        return scan.state


def retry_batch():
    from .private_media import MODELS

    models = {apps.get_model(label)._meta.model_name: apps.get_model(label) for label in MODELS}
    due = MediaScan.objects.filter(retry_at__lte=timezone.now(), state__in=["waiting", "error", "missing"])
    for row in due.order_by("retry_at")[:10]:
        if due.filter(pk=row.pk).update(retry_at=timezone.now()+timedelta(minutes=5)):
            scan_one(models[row.model_name], row.object_id)
