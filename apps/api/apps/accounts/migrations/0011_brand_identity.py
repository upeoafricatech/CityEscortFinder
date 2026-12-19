from importlib import import_module

from django.db import migrations, models

audit = import_module("apps.accounts.migrations.0009_platformsettings")


class Migration(migrations.Migration):
    dependencies = [("accounts", "0010_approvedstaffemail")]
    operations = [
        migrations.RunPython(audit.uninstall, audit.install),
        migrations.AddField("platformsettings", "brand_name", models.CharField(max_length=60, blank=True)),
        migrations.AddField("platformsettings", "short_name", models.CharField(max_length=16, blank=True)),
        migrations.AddField("platformsettings", "tagline", models.CharField(max_length=100, blank=True)),
        migrations.AddField("platformsettings", "description", models.CharField(max_length=200, blank=True)),
        migrations.AddField("platformsettings", "app_icon", models.BinaryField(default=bytes)),
        migrations.AddField("platformsettings", "operator_name", models.CharField(max_length=100, blank=True)),
        migrations.AddField("platformsettings", "privacy_email", models.EmailField(max_length=254, blank=True)),
        migrations.RunPython(audit.install, audit.uninstall),
    ]
