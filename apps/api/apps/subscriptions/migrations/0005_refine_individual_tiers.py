from django.db import migrations


def refine_individual_tiers(apps, schema_editor):
    plan = apps.get_model("subscriptions", "MembershipPlan")
    plans = plan.objects.using(schema_editor.connection.alias)
    plans.filter(slug="prime", audience="individual").update(archived=True)
    plans.filter(slug="vip", audience="individual").update(featured=True)


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0004_archive_membership_plan")]

    operations = [
        migrations.RunPython(refine_individual_tiers, migrations.RunPython.noop),
    ]
