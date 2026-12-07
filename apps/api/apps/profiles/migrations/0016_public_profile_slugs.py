import re

from django.db import migrations, models
from django.utils.text import slugify


def assign_profile_slugs(apps, schema_editor):
    profile = apps.get_model("profiles", "Profile")
    profiles = profile.objects.using(schema_editor.connection.alias)
    used = set()
    batch = []
    for listing in (
        profiles.exclude(display_name="")
        .only("pk", "display_name")
        .order_by("created_at", "pk")
        .iterator(chunk_size=1000)
    ):
        base = slugify(listing.display_name, allow_unicode=True) or "profile"
        if re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", base):
            base = f"profile-{base}"
        number = 1
        candidate = base
        while candidate in used:
            number += 1
            candidate = f"{base}-{number}"
        listing.slug = candidate
        used.add(candidate)
        batch.append(listing)
        if len(batch) == 1000:
            profiles.bulk_update(batch, ["slug"])
            batch.clear()
    if batch:
        profiles.bulk_update(batch, ["slug"])


class Migration(migrations.Migration):
    dependencies = [("profiles", "0015_content_report_review")]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="slug",
            field=models.SlugField(
                allow_unicode=True,
                blank=True,
                editable=False,
                max_length=80,
                null=True,
                unique=True,
            ),
        ),
        migrations.RunPython(assign_profile_slugs, migrations.RunPython.noop),
    ]
