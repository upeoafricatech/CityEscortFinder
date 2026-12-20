from importlib import import_module

from django.db import migrations, models

from apps.accounts.models import default_uploads_enabled

audit = import_module("apps.accounts.migrations.0009_platformsettings")


class Migration(migrations.Migration):
    dependencies = [("accounts", "0011_brand_identity")]
    operations = [
        migrations.RunPython(audit.uninstall, audit.install),
        *[
            migrations.AddField("platformsettings", name, models.BooleanField(default=default_uploads_enabled))
            for name in ("individual_photos", "individual_videos", "agency_photos", "agency_videos")
        ],
        migrations.RunPython(audit.install, audit.uninstall),
    ]
