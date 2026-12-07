from django.db import migrations
from django.db.models import Exists, OuterRef, Q, Subquery


def restore_individual_onboarding(apps, schema_editor):
    database = schema_editor.connection.alias
    onboarding = apps.get_model("accounts", "ListingOnboarding").objects.using(database)
    agencies = apps.get_model("locations", "MassageAgency").objects.using(database)
    profiles = apps.get_model("profiles", "Profile").objects.using(database)
    established = profiles.filter(owner_id=OuterRef("owner_id")).filter(
        ~Q(moderation_status="draft")
        | (
            Q(publication_preferences_confirmed=True, city__isnull=False)
            & ~Q(display_name="")
        )
    )
    affected = onboarding.filter(kind="organisation").filter(
        Exists(established), ~Exists(agencies.filter(owner_id=OuterRef("owner_id")))
    )
    affected = affected.annotate(
        profile_country=Subquery(established.values("city__region__country_id")[:1])
    )
    for draft in affected.select_related("rate__plan").iterator():
        rate = draft.rate
        if rate and (
            rate.country_id != draft.profile_country
            or rate.plan.audience != "individual"
        ):
            draft.rate_id = None
        draft.kind = "individual"
        draft.country_id = draft.profile_country
        draft.step = 5 if draft.profile_country else 2
        draft.save(using=database, update_fields=["kind", "country", "step", "rate"])


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0005_owner_console_bootstrap"),
        ("locations", "0008_agency_rosters_and_capacity"),
        ("profiles", "0015_content_report_review"),
    ]

    operations = [
        migrations.RunPython(restore_individual_onboarding, migrations.RunPython.noop)
    ]
