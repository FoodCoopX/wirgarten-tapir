from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, CommandError
from django.db import transaction

from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
    JasminSynchronisationException,
)


class Command(BaseCommand):
    help = "Synchronises Tapir's data to Jasmin, as when the given user opens /jasmin/."

    def add_arguments(self, parser):
        parser.add_argument(
            "--username",
            required=True,
            help="The user Jasmin's API is called as",
        )

    def handle(self, *args, **options):
        user_model = get_user_model()
        try:
            user = user_model.objects.get(username=options["username"])
        except user_model.DoesNotExist:
            raise CommandError(f"Unknown username '{options['username']}'")

        try:
            with transaction.atomic():
                warnings = JasminSynchronisationService.synchronise_everything(
                    user=user
                )
        except JasminSynchronisationException as error:
            raise CommandError(error.message)

        for warning in warnings:
            self.stderr.write(self.style.WARNING(warning))
