from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.locations.models import Country
from apps.subscriptions.models import MembershipPlan, MembershipRate

# Launch rates are owner-review drafts.
# CBK commercial-bank averages at the 2 December 2026 close, in local units per KES.
REFERENCE_FX = {"UG": Decimal("32.92"), "TZ": Decimal("20.58")}
SA_RATES = {
    "regular": {7: 50, 15: 100, 30: 170},
    "vip": {7: 115, 15: 210, 30: 325},
    "vvip": {7: 155, 15: 285, 30: 445},
    "agency-diamond": {30: 1500},
}
PREVIOUS_REFERENCE_RATES = {
    "regular": {7: (399, 450, 600), 15: (699, 1100), 30: (1199, 1800)},
    "vip": {7: (1250, 999, 1500), 15: (2300, 1899, 2750), 30: (3600, 2999, 4200)},
    "vvip": {7: (1750, 1399), 15: (3200, 2599), 30: (4900, 3999)},
    "agency-diamond": {30: (10999, 16500)},
}
PREVIOUS_SUMMARIES = {
    "regular": "Standard directory listing.",
    "vip": "VIP individual listing tier.",
    "vvip": "VVIP individual listing tier.",
    "agency-diamond": "Monthly organisation listing tier.",
}
PLANS = (
    (
        "regular",
        "Regular",
        "Get listed in your city or neighbourhood with a standard directory profile.",
        ((7, 500), (15, 900), (30, 1500)),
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


def converted_rate(amount, factor):
    return (amount * factor / 500).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * 500


class Command(BaseCommand):
    help = "Add local-currency draft listing rates for owner review."

    def add_arguments(self, parser):
        parser.add_argument(
            "--refresh-reference-drafts",
            action="store_true",
            help="Refresh unchanged, unpublished rates and descriptions from earlier seeds.",
        )
        parser.add_argument(
            "--ugx-per-kes", help="Current Ugandan shillings per Kenyan shilling."
        )
        parser.add_argument(
            "--tzs-per-kes", help="Current Tanzanian shillings per Kenyan shilling."
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if set(
            Country.objects.filter(pk__in=["KE", "UG", "TZ", "ZA"]).values_list(
                "pk", flat=True
            )
        ) != {"KE", "UG", "TZ", "ZA"}:
            raise CommandError("Run seed_locations before seeding plan drafts.")
        supplied = {"UG": options["ugx_per_kes"], "TZ": options["tzs_per_kes"]}
        refresh_fx = any(value is not None for value in supplied.values())
        try:
            fx = (
                {market: Decimal(value) for market, value in supplied.items()}
                if refresh_fx
                else REFERENCE_FX
            )
        except (InvalidOperation, TypeError) as error:
            raise CommandError(
                "Supply both exchange rates as positive decimals."
            ) from error
        if any(
            not value.is_finite() or not Decimal("1") <= value <= Decimal("1000")
            for value in fx.values()
        ):
            raise CommandError(
                "Supply both rates in local shillings per KES, from 1 to 1,000."
            )
        refresh = options["refresh_reference_drafts"]
        for position, (slug, name, summary, rates) in enumerate(PLANS, start=1):
            plan, _ = MembershipPlan.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "summary": summary,
                    "featured": slug == "vip",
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
                for market, local_amount in {
                    **{
                        market: converted_rate(amount, factor)
                        for market, factor in fx.items()
                    },
                    "ZA": SA_RATES[slug][duration],
                }.items():
                    local_rate, created = MembershipRate.objects.get_or_create(
                        plan=plan,
                        country_id=market,
                        duration_days=duration,
                        defaults={"amount": local_amount},
                    )
                    if (
                        refresh_fx
                        and market in fx
                        and not created
                        and not local_rate.published
                        and not local_rate.archived
                    ):
                        local_rate.amount = local_amount
                        local_rate.save(update_fields=["amount"])
        self.stdout.write(
            f"Draft membership plans are ready for owner review. UGX/KES {fx['UG']}, TZS/KES {fx['TZ']}."
        )
