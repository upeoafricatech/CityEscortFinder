import django.db.models.deletion
from django.db import migrations, models


def assign_existing_authors(apps, schema_editor):
    Announcement = apps.get_model("announcements", "Announcement")
    User = apps.get_model("accounts", "User")
    owners = User.objects.filter(is_active=True, is_staff=True, is_superuser=True)
    if owners.count() != 1:
        return
    Announcement.objects.filter(created_by__isnull=True).update(created_by=owners.get())


class Migration(migrations.Migration):
    dependencies = [
        ("announcements", "0001_initial"),
        ("accounts", "0005_owner_console_bootstrap"),
    ]

    operations = [
        migrations.AddField(
            model_name="announcement",
            name="created_by",
            field=models.ForeignKey(
                blank=True,
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="announcements",
                to="accounts.user",
            ),
        ),
        migrations.RunPython(assign_existing_authors, migrations.RunPython.noop),
    ]
