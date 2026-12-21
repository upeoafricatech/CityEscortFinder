from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.http import Http404

from apps.profiles.private_media import MODELS, media_path, stored_bytes


class Command(BaseCommand):
    help = "Check file integrity and report unreferenced private files without changing anything."

    def handle(self, *args, **options):
        root = settings.PRIVATE_MEDIA_ROOT
        if not root or not Path(root).is_dir():
            raise CommandError("Private storage is unavailable.")
        checked = missing = unreferenced = 0
        for label in MODELS:
            model = apps.get_model(label)
            expected = set()
            rows = model.objects.filter(media_digest__isnull=False).only("pk", "media_digest")
            for item in rows.iterator(chunk_size=200):
                expected.add(media_path(item))
                checked += 1
                try:
                    stored_bytes(item)
                except Http404:
                    missing += 1
            directory = Path(root) / model._meta.model_name
            unreferenced += sum(1 for path in directory.glob("*/*") if path.is_file() and path not in expected)
        self.stdout.write(f"Checked {checked}. Missing or damaged {missing}. Unreferenced {unreferenced}.")
        if missing or unreferenced:
            raise CommandError("Reconcile private storage with a consistent database snapshot.")
