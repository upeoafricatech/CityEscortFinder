from django.db import migrations, models


def seed_bootstrap(apps, schema_editor):
    bootstrap = apps.get_model("accounts", "OwnerBootstrap")
    bootstrap.objects.using(schema_editor.connection.alias).get_or_create(pk=1)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_listingonboarding_agency_area_and_more")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="console_access_granted",
            field=models.BooleanField(default=False, editable=False),
        ),
        migrations.CreateModel(
            name="OwnerBootstrap",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("claimed_at", models.DateTimeField(null=True)),
            ],
        ),
        migrations.RunPython(seed_bootstrap, migrations.RunPython.noop),
    ]
