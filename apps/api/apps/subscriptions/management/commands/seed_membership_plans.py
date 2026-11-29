from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.locations.models import Country
from apps.subscriptions.models import MembershipPlan, MembershipRate

# Launch rates are owner-review drafts.
PREVIOUS_REFERENCE_RATES = {
    "regular": {7: (399, 600), 15: (699, 1100), 30: (1199, 1800)},
    "prime": {7: (599, 900), 15: (1099, 1650), 30: (1799, 2600)},
    "vip": {7: (1250, 999, 1500), 15: (2300, 1899, 2750), 30: (3600, 2999, 4200)},
    "vvip": {7: (1750, 1399), 15: (3200, 2599), 30: (4900, 3999)},
    "agency-diamond": {30: (10999, 16500)},
}
PREVIOUS_SUMMARIES = {
    "regular": "Standard directory listing.",
    "prime": "Prime individual listing tier.",
    "vip": "VIP individual listing tier.",
    "vvip": "VVIP individual listing tier.",
    "agency-diamond": "Monthly organisation listing tier.",
}
PLANS = (
    (
        "regular",
        "Regular",
        "Get listed in your city or neighbourhood with a standard directory profile.",
        ((7, 450), (15, 900), (30, 1500)),
    ),
    (
        "prime",
        "Prime",
        "Designed for higher placement in your city’s listings. Prime placement is planned.",
        ((7, 750), (15, 1400), (30, 2200)),
    ),
    (
        "vip",
        "VIP",
        "Appear ahead of standard listings on the homepage and in the dedicated VIP directory.",
        ((7, 1050), (15, 1950), (30, 3050)),
    ),
    (
        "vvip",
        "VVIP",
        "Appear above VIP listings on the homepage and in the dedicated VVIP directory.",
        ((7, 1450), (15, 2650), (30, 4150)),
    ),
    (
        "agency-diamond",
        "Agency Diamond",
        "A monthly listing for your agency or studio with its description, location and website link.",
        ((30, 14000),),
    ),
)


class Command(BaseCommand):
    help = "Add draft listing plans and example Kenya rates for owner review."

    def add_arguments(self, parser):
        parser.add_argument(
            "--refresh-reference-drafts",
            action="store_true",
            help="Refresh unchanged, unpublished rates and descriptions from earlier seeds.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if not Country.objects.filter(pk="KE").exists():
            raise CommandError("Run seed_locations before seeding plan drafts.")
        refresh = options["refresh_reference_drafts"]
        for position, (slug, name, summary, rates) in enumerate(PLANS, start=1):
            plan, _ = MembershipPlan.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "summary": summary,
                    "display_order": position,
                    "directory_tier": slug
                    if slug in MembershipPlan.DirectoryTier.values
                    else "",
                    "audience": MembershipPlan.Audience.ORGANISATION
                    if slug == "agency-diamond"
                    else MembershipPlan.Audience.INDIVIDUAL,
                },
            )
            if refresh:
                MembershipPlan.objects.filter(
                    pk=plan.pk, published=False, summary=PREVIOUS_SUMMARIES.get(slug)
                ).update(summary=summary)
            previous_rates = PREVIOUS_REFERENCE_RATES.get(slug, {})
            for duration, amount in rates:
                MembershipRate.objects.get_or_create(
                    plan=plan,
                    country_id="KE",
                    duration_days=duration,
                    defaults={"amount": amount},
                )
                if refresh and duration in previous_rates:
                    MembershipRate.objects.filter(
                        plan=plan,
                        country_id="KE",
                        duration_days=duration,
                        published=False,
                        amount__in=previous_rates[duration],
                    ).update(amount=amount)
        self.stdout.write("Draft membership plans are ready for owner review.")
