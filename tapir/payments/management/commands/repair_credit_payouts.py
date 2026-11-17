from django.core.management import BaseCommand

from tapir.payments.services.credit_payout_repair_service import (
    CreditPayoutRepairService,
)


class Command(BaseCommand):
    help = (
        "Creates the missing payout payment for credits that are neither paid out nor "
        "settled. Such credits come from before the payout feature or from an "
        "interrupted run."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Don't create any payout, only report which credits are missing one.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        result = CreditPayoutRepairService.repair_missing_payouts(
            dry_run=dry_run, cache={}
        )

        self.stdout.write(f"Credits without payout: {result.missing}")
        if dry_run:
            self.stdout.write("Dry run: no payout created.")
            return
        self.stdout.write(f"Payouts created: {result.repaired}")
