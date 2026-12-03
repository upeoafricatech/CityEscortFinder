from django.db import migrations


def update_mombasa(apps, schema_editor):
    database = schema_editor.connection.alias
    City = apps.get_model("locations", "City")
    Area = apps.get_model("locations", "Area")
    for city in City.objects.using(database).filter(
        name="Mombasa", region__country_id="KE"
    ):
        areas = Area.objects.using(database).filter(city=city)
        areas.filter(name="Ganjoni", parent__name="Mombasa Island").update(parent=None)
        areas.get_or_create(name="Ganjoni", defaults={"city": city})
        bamburi, _ = areas.get_or_create(name="Bamburi", defaults={"city": city})
        if bamburi.parent_id is None:
            for name in ("Naivas", "Fisheries"):
                areas.get_or_create(
                    name=name, defaults={"city": city, "parent": bamburi}
                )


class Migration(migrations.Migration):
    dependencies = [("locations", "0005_massageagency")]
    operations = [migrations.RunPython(update_mombasa, migrations.RunPython.noop)]
