from django.db import migrations


SERVICE_NAMES = (
    "Anal sex",
    "BDSM",
    "Blow job (BJ)",
    "Body-to-body Nuru massage",
    "Boyfriend experience",
    "Come on body (COB)",
    "Come on breasts",
    "Come on face (COF)",
    "Come in mouth",
    "Couples and group sex",
    "Deep throat",
    "Deep tissue massage",
    "Dinner date",
    "Erotic tantric massage",
    "Face sitting",
    "Fantasy roleplay and costumes",
    "French kissing",
    "Girlfriend experience (GFE)",
    "Hand job",
    "Kissing",
    "Lesbian show",
    "Manicure and pedicure",
    "Massage",
    "Massage with a happy ending",
    "Masturbation",
    "Multiple rounds",
    "Oral sex (O-Level)",
    "Overnight companionship",
    "Party companion",
    "Pegging",
    "Phone sex",
    "Professional massage",
    "Reverse oral (69)",
    "Rimming",
    "Romantic date",
    "Strap-on play",
    "Striptease and lap dance",
    "Thai massage",
    "Threesome",
    "Travel companion",
    "Vaginal sex",
    "Video calls",
    "Webcam sex",
)


def seed_services(apps, schema_editor):
    services = apps.get_model("profiles", "ListingService").objects.using(
        schema_editor.connection.alias
    )
    for name in SERVICE_NAMES:
        services.get_or_create(
            name__iexact=name, defaults={"name": name, "active": True}
        )


class Migration(migrations.Migration):
    dependencies = [
        ("profiles", "0008_profile_meeting_preferences_listingservice_and_more")
    ]
    operations = [migrations.RunPython(seed_services, migrations.RunPython.noop)]
