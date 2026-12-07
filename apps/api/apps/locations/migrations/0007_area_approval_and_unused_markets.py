from django.db import migrations, models
from django.db.models.deletion import ProtectedError, RestrictedError

PLACEHOLDERS = (
    ("BW", "Botswana", "BWP", "District"),
    ("MW", "Malawi", "MWK", "Region"),
    ("MZ", "Mozambique", "MZN", "Province"),
    ("NA", "Namibia", "NAD", "Region"),
    ("RW", "Rwanda", "RWF", "Province"),
    ("ZM", "Zambia", "ZMW", "Province"),
)


def remove_unused_markets(apps, schema_editor):
    countries = apps.get_model("locations", "Country").objects.using(
        schema_editor.connection.alias
    )
    for code, name, currency, division in PLACEHOLDERS:
        try:
            countries.filter(
                pk=code,
                name=name,
                currency=currency,
                division_label=division,
                enabled=False,
                listed_in_directory=False,
            ).delete()
        except (ProtectedError, RestrictedError):
            # Keep markets that have since acquired dependencies.
            continue


class Migration(migrations.Migration):
    dependencies = [
        ("locations", "0006_mombasa_location_hierarchy"),
        ("accounts", "0004_listingonboarding_agency_area_and_more"),
        ("subscriptions", "0008_regular_weekly_rate"),
    ]

    operations = [
        migrations.AddField(
            model_name="area",
            name="approved",
            field=models.BooleanField(default=True),
        ),
        migrations.RunPython(remove_unused_markets, migrations.RunPython.noop),
    ]
