from collections import Counter

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.profiles.models import MediaScan
from apps.profiles.private_media import MODELS
from apps.profiles.scanning import ScannerUnavailable, scan_one, version


class Command(BaseCommand):
    help = "Check ClamAV and quarantine. Scan unverified files only with --pending, or rescan with --all."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--pending", action="store_true")
        mode.add_argument("--all", action="store_true")
        parser.add_argument("--engine-only", action="store_true")

    def handle(self, *args, **opts):
        try:
            engine, stamp = version()
        except ScannerUnavailable as exc:
            raise CommandError("Scanner unavailable or signatures stale.") from exc
        self.stdout.write(f"{engine} · signature age {(timezone.now()-stamp).total_seconds()//3600:.0f} hours")
        if opts["engine_only"]:
            return
        counts = Counter()
        for label in MODELS:
            model = apps.get_model(label)
            scans = MediaScan.objects.filter(model_name=model._meta.model_name)
            rows = model.objects.all().order_by("pk")
            if opts["pending"]:
                rows = rows.exclude(pk__in=scans.filter(state__in=["clean", "blocked"]).values("object_id"))
            if opts["all"] or opts["pending"]:
                for pk in rows.values_list("pk", flat=True).iterator():
                    scan_one(model, pk, force=opts["all"])
            counts["unscanned"] += model.objects.exclude(pk__in=scans.values("object_id")).count()
            counts.update(scans.values_list("state", flat=True))
        self.stdout.write(str(dict(counts)))
        if any(total and state != "clean" for state, total in counts.items()):
            raise CommandError("Some media is quarantined. Review the affected records.")
