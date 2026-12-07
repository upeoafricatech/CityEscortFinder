from datetime import timedelta

from django.db import migrations, models
from django.utils import timezone


def set_existing_override_terms(apps, schema_editor):
    Profile = apps.get_model("profiles", "Profile")
    profiles = Profile.objects.using(schema_editor.connection.alias)
    starts_at = timezone.now()
    terms = (
        profiles.filter(
            publication_payment_override=True,
            city__isnull=False,
            owner__listingonboarding__kind="individual",
            owner__listingonboarding__rate__country=models.F("city__region__country"),
            owner__listingonboarding__rate__plan__audience="individual",
            owner__listingonboarding__rate__plan__archived=False,
            owner__listingonboarding__rate__duration_days__gt=0,
        )
        .values_list("pk", "owner__listingonboarding__rate__duration_days")
    )
    for profile_id, days in terms.iterator():
        profiles.filter(pk=profile_id).update(
            publication_override_ends_at=starts_at + timedelta(days=days)
        )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0006_restore_individual_onboarding"),
        ("profiles", "0020_anonymous_profile_reviews"),
    ]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="publication_override_ends_at",
            field=models.DateTimeField(blank=True, editable=False, null=True),
        ),
        migrations.RunPython(set_existing_override_terms, migrations.RunPython.noop),
    ]
