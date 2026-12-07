from django.db import migrations


def set_regular_weekly_rate(apps, schema_editor):
    rate = apps.get_model("subscriptions", "MembershipRate")
    rate.objects.using(schema_editor.connection.alias).filter(
        plan__slug="regular", country_id="KE", duration_days=7,
    ).update(amount=500)


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0007_reconcile_refund_constraint")]
    operations = [migrations.RunPython(set_regular_weekly_rate, migrations.RunPython.noop)]
