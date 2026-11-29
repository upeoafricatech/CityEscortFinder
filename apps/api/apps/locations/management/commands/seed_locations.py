from django.core.management.base import BaseCommand
from django.db import transaction

from apps.locations.directory_data import AREAS, MARKETS, TOWNS
from apps.locations.kenya_hotspots import HOTSPOTS
from apps.locations.models import Area, City, Country, Region


class Command(BaseCommand):
    help = "Add the initial directory markets, major towns and neighbourhoods."

    def add_arguments(self, parser):
        parser.add_argument(
            "--adopt-existing-areas",
            action="store_true",
            help="Move matching legacy neighbourhoods below their catalog parents, keeping their IDs.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        for code, name, currency, division_label in MARKETS:
            country, _ = Country.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "currency": currency,
                    "division_label": division_label,
                    "listed_in_directory": True,
                },
            )
            for region_name, towns in TOWNS[code].items():
                if not towns:
                    continue
                region, _ = Region.objects.get_or_create(
                    country=country, name=region_name
                )
                for name in towns:
                    city, _ = City.objects.get_or_create(
                        region=region,
                        name=name,
                        defaults={"listed_in_directory": True},
                    )
                    hotspots = HOTSPOTS.get(name, {}) if code == "KE" else {}
                    nested_names = {
                        child for children in hotspots.values() for child in children
                    }
                    for area in AREAS.get(code, {}).get(name, ()):
                        if area not in nested_names:
                            Area.objects.get_or_create(city=city, name=area)
                    for neighbourhood, children in hotspots.items():
                        parent, _ = Area.objects.get_or_create(
                            city=city, name=neighbourhood
                        )
                        if parent.parent_id:
                            continue
                        for child_name in children:
                            child, created = Area.objects.get_or_create(
                                city=city, name=child_name, defaults={"parent": parent}
                            )
                            if (
                                options["adopt_existing_areas"]
                                and not created
                                and child.parent_id is None
                                and not child.local_areas.exists()
                            ):
                                child.parent = parent
                                child.full_clean()
                                child.save(update_fields=["parent"])
        self.stdout.write("Seeded the directory location catalog.")
