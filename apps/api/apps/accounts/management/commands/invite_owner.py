from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email

from config.staff_access import issue_owner_invitation


class Command(BaseCommand):
    help = "Create or reissue a one-use console invitation for an approved owner."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        try:
            validate_email(email)
        except ValidationError as error:
            raise CommandError("Enter a valid work email.") from error
        try:
            code = issue_owner_invitation(email)
        except ValidationError as error:
            raise CommandError(error.messages[0]) from error
        self.stdout.write(
            "Share this invitation code privately with the intended owner."
        )
        self.stdout.write(code)
