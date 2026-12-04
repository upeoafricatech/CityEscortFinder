from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Announcement",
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
                ("title", models.CharField(max_length=120)),
                ("message", models.TextField(max_length=500)),
                ("link", models.URLField(blank=True)),
                ("link_label", models.CharField(blank=True, max_length=40)),
                (
                    "show_on_dashboards",
                    models.BooleanField(
                        default=True,
                        help_text="Show at the top of every signed-in member dashboard.",
                    ),
                ),
                (
                    "show_on_site",
                    models.BooleanField(
                        default=False,
                        help_text="Show on the public site for every visitor.",
                    ),
                ),
                (
                    "published",
                    models.BooleanField(
                        default=False,
                        help_text="Publishing sends it to the places selected above.",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
