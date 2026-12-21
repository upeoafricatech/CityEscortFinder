"""Restore one missing private file. Never alter approvals or replace an existing path."""
import hashlib
import os
import sys
from tempfile import NamedTemporaryFile
from uuid import UUID

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.profiles.models import MediaScan
from apps.profiles.private_media import MODELS, media_path, stored_bytes
from apps.profiles.scanning import LIMIT, ScannerUnavailable, identity, inspect_bytes


def recover(model, pk, data):
    if model._meta.label not in MODELS or not data or len(data) > LIMIT:
        raise CommandError("Invalid media recovery input.")
    digest = hashlib.sha256(data).hexdigest()
    item = model.objects.filter(pk=pk, media_digest=digest).first()
    if not item:
        raise CommandError("No matching private file record.")
    try:
        state, engine, stamp = inspect_bytes(data)
    except ScannerUnavailable as exc:
        raise CommandError("Safety check unavailable.") from exc
    if state != "clean":
        raise CommandError("Safety check failed.")
    with transaction.atomic():
        item = model.objects.select_for_update().filter(pk=pk, media_digest=digest).first()
        if not item:
            raise CommandError("Record changed.")
        if MediaScan.objects.filter(**identity(item), state="blocked").exists():
            raise CommandError("Blocked media requires incident review.")
        target = media_path(item)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            with NamedTemporaryFile(dir=target.parent) as temp:
                temp.write(data)
                temp.flush()
                os.fsync(temp.fileno())
                os.link(temp.name, target)
        except OSError as exc:
            raise CommandError("Destination exists or is inaccessible. Nothing overwritten.") from exc
        if stored_bytes(item) != data:
            raise CommandError("Recovered bytes do not match.")
        MediaScan.objects.update_or_create(**identity(item), defaults={
            "state": state, "digest": digest, "engine": engine, "signature_date": stamp,
            "scanned_at": timezone.now(), "retry_at": None,
        })


class Command(BaseCommand):
    help = "Receive a missing file from an authenticated snapshot over standard input."

    def add_arguments(self, parser):
        parser.add_argument("model", choices=MODELS)
        parser.add_argument("id", type=UUID)

    def handle(self, *args, **opts):
        from django.conf import settings
        if not settings.PRIVATE_MEDIA_ROOT:
            raise CommandError("Mount private media first.")
        recover(apps.get_model(opts["model"]), opts["id"], sys.stdin.buffer.read(LIMIT+1))
        self.stdout.write("Missing file restored. Review state unchanged.")
