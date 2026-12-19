import uuid
from importlib import import_module

from django.db import migrations, models


def audit(apps, editor, action):
    class Table:
        def get_models(self, **kwargs):
            return [apps.get_model("accounts", "ApprovedStaffEmail")]

    getattr(import_module("apps.activity.migrations.0002_record_changes"), action)(Table(), editor)


def install(apps, editor):
    audit(apps, editor, "install")


def uninstall(apps, editor):
    audit(apps, editor, "uninstall")


class Migration(migrations.Migration):
    dependencies = [("accounts", "0009_platformsettings")]
    operations = [
        migrations.RunPython(import_module("apps.accounts.migrations.0009_platformsettings").uninstall,
                             import_module("apps.accounts.migrations.0009_platformsettings").install),
        migrations.AddField(model_name="platformsettings", name="tracking_enabled", field=models.BooleanField(default=False)),
        migrations.AddField(model_name="platformsettings", name="dark_accent", field=models.CharField(max_length=7, blank=True)),
        migrations.AddField(model_name="platformsettings", name="support_email", field=models.EmailField(blank=True, max_length=254)),
        migrations.RunPython(import_module("apps.accounts.migrations.0009_platformsettings").install,
                             import_module("apps.accounts.migrations.0009_platformsettings").uninstall),
        migrations.CreateModel(name="ApprovedStaffEmail", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("email", models.EmailField(max_length=254, unique=True)),
            ("approved_at", models.DateTimeField(auto_now_add=True)),
        ]),
        migrations.RunPython(install, uninstall),
    ]
