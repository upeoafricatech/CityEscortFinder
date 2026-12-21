from django.core.management.base import BaseCommand, CommandError

from apps.subscriptions.readiness import payment_health


class Command(BaseCommand):
    help = "Check payment configuration, polling and reconciliation without contacting a provider."

    def add_arguments(self, parser):
        parser.add_argument("--require-stk", action="store_true")

    def handle(self, *args, **options):
        status = payment_health()
        errors = status["problems"]
        self.stdout.write(f"Mode {status['mode']} · Express {status['checkout']} · manual {status['manual']}")
        if not (status["manual"] or status["checkout"]):
            errors.append("No payment method enabled.")
        if options["require_stk"] and not status["checkout"]:
            errors.append("Express is required but unavailable.")
        if status["activation"] or status["review"]:
            errors.append(f"Awaiting activation {status['activation']} · needs review {status['review']}")
        if errors:
            raise CommandError("\n".join(errors))
        self.stdout.write("Local checks passed. Provider delivery requires a separate rehearsal.")
