from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import ListingOnboarding
from apps.locations.agency_workflows import agency_phone
from apps.locations.local_preview import ART
from apps.locations.models import MassageAgency

PORTRAITS = [
  ["Zuri", 31, "My weekends start with a sunrise walk along the coast and a fresh cup of coffee."],
  ["Maya", 34, "I collect vintage records and love finding new jazz venues around town."],
  ["Amani", 32, "I spend my free time painting the old town in watercolours."],
  ["Nia", 36, "I love coastal cooking and testing new recipes with friends."],
  ["Imani", 33, "I enjoy yoga, long swims and quiet mornings with a book."],
  ["Leila", 30, "I take my camera everywhere, especially on trips to the mangroves."],
  ["Wema", 35, "I love poetry readings and live acoustic music."],
  ["Talia", 37, "My favourite way to unwind is a long bike ride by the sea."],
  ["Neema", 39, "I grow herbs on my balcony and make my own tea blends."],
  ["Dalia", 34, "I enjoy salsa classes and exploring the local art scene."],
  ["Kito", 38, "I play guitar and spend weekends sailing with friends."],
]


class Command(BaseCommand):
    help = "Populate the local Bang Spot illustration without creating public listings."

    @transaction.atomic
    def handle(self, **options):
        db = settings.DATABASES["default"]
        if not settings.DEBUG or db["HOST"] != "postgres":
            raise CommandError("Only available in the local development stack.")
        agency = MassageAgency.objects.select_for_update().get(pk=1, name="Bang Spot")
        if not agency.gallery.filter(pk=ART, illustrated=True, cover=True, status="approved").exists():
            raise CommandError("Expected local artwork missing.")
        if agency.roster.filter(preview_position__isnull=False).exists():
            self.stdout.write("Existing preview preserved.")
            return
        phone = agency_phone(agency)
        draft = ListingOnboarding.objects.select_for_update().get(owner=agency.owner, kind="organisation")
        if not phone or agency.description != "This is a test agency." or draft.agency_description != agency.description:
            raise CommandError("Unexpected agency details. No changes made.")
        if agency.opening_hours or agency.amenities:
            raise CommandError("Existing presentation settings preserved.")
        agency.show_calls = agency.show_whatsapp = True
        agency.opening_hours = "Monday to Saturday, 9 am to 9 pm · Sunday, 10 am to 6 pm (EAT)"
        agency.amenities = ["Wi-Fi", "Parking", "Air conditioning", "Private entrance", "Refreshments", "Security"]
        draft.agency_description = agency.description = (
            "Welcome to Bang Spot in Fisheries, Mombasa. Browse our profiles and photo galleries, "
            "then contact the agency in English or Swahili for information about availability, "
            "directions and visitor facilities."
        )
        draft.save(update_fields=["agency_description"])
        agency.save(update_fields=["description", "opening_hours", "amenities", "show_calls", "show_whatsapp"])
        for position, (name, age, introduction) in enumerate(PORTRAITS):
            agency.roster.create(
                display_name=name, preview_position=position, introduction=introduction, status="review",
                contact_phone=phone, contact_source="agency", details={
                    "declared_age": age, "gender": "man" if name == "Kito" else "woman",
                    "languages": ["English", "Swahili"], "show_age": False,
                    "availability": ["weekends" if position % 2 else "weekdays", "evenings"],
                },
            )
        self.stdout.write("Enabled agency contacts and created 11 local preview entries.")
