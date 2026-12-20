"""Restore SQLite triggers after table rebuilds and audit the new fields on PostgreSQL."""
from importlib import import_module

from django.db import migrations


def refresh(apps, editor):
    class RosterTables:
        def get_models(self, **kwargs):
            return [apps.get_model("locations", name) for name in ("AgencyRosterEntry", "AgencyRosterMedia")]

    triggers = import_module("apps.activity.migrations.0002_record_changes")
    triggers.uninstall(RosterTables(), editor)
    triggers.install(RosterTables(), editor)


class Migration(migrations.Migration):
    dependencies = [("locations", "0014_local_media_replacements")]
    operations = [migrations.RunPython(refresh, migrations.RunPython.noop)]
