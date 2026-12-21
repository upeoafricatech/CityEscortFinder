"""Rebuild onboarding audit triggers after the preferred name column was added."""
from importlib import import_module

from django.db import migrations


def refresh(apps, editor):
    class OnboardingTable:
        def get_models(self, **kwargs):
            return [apps.get_model("accounts", "ListingOnboarding")]

    # SQLite rebuilds the table, while PostgreSQL retains the old column list.
    audit = import_module("apps.activity.migrations.0002_record_changes")
    audit.uninstall(OnboardingTable(), editor)
    audit.install(OnboardingTable(), editor)


class Migration(migrations.Migration):
    dependencies = [
        ("activity", "0004_console_roster_audit"),
        ("accounts", "0014_private_media_and_signup"),
    ]
    operations = [migrations.RunPython(refresh, migrations.RunPython.noop)]
