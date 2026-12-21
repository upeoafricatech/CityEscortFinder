from importlib import import_module

from django.db import migrations

audit = import_module("apps.activity.migrations.0002_record_changes")


class NewTables:
    def __init__(self, apps):
        self.apps = apps

    def get_models(self, **kwargs):
        return [self.apps.get_model("accounts", "ConsoleAccess"),
                self.apps.get_model("locations", "RosterVerification")]


def install(apps, editor):
    # Fresh installations may already have these triggers from the general audit migration.
    audit.uninstall(NewTables(apps), editor)
    audit.install(NewTables(apps), editor)


def uninstall(apps, editor):
    audit.uninstall(NewTables(apps), editor)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0013_console_access"),
        ("locations", "0016_roster_verification"),
        ("activity", "0003_widen_audit_record_key"),
    ]
    operations = [migrations.RunPython(install, uninstall)]
