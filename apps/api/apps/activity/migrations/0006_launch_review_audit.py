"""Include readiness decisions in the same audit stream as other staff actions."""
from importlib import import_module

from django.db import migrations

audit = import_module("apps.activity.migrations.0002_record_changes")


class ReviewTable:
    def __init__(self, apps):
        self.apps = apps

    def get_models(self, **kwargs):
        return [self.apps.get_model("accounts", "LaunchReview")]


def install(apps, editor):
    table = ReviewTable(apps)
    audit.uninstall(table, editor)
    audit.install(table, editor)


def uninstall(apps, editor):
    audit.uninstall(ReviewTable(apps), editor)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0015_launch_review"),
        ("activity", "0005_refresh_onboarding_audit"),
    ]
    operations = [migrations.RunPython(install, uninstall)]
