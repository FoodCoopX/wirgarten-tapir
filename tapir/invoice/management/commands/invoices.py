"""Batch access to invoices: create, list and delete.

It uses the same services as the API, so there is no second code path to keep in sync.
``--reference-date`` is what makes backfills possible: the services work on the period
that contains that date, so a past month is generated exactly like the current one.

Examples
--------

    manage.py invoices create --reference-date 2026-01-01
    manage.py invoices list --reference-date 2026-01-15
    manage.py invoices delete --reference-date 2026-01-01 --dry-run
"""

import datetime

from django.conf import settings
from django.core.management import BaseCommand, CommandError
from django.db import transaction

from tapir.configuration.parameter import get_parameter_value
from tapir.invoice.models import Invoice, InvoiceDeletedLogEntry
from tapir.invoice.services.invoice_builder import InvoiceBuilder
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import format_currency, get_today

ACTION_CREATE = "create"
ACTION_LIST = "list"
ACTION_DELETE = "delete"


class Command(BaseCommand):
    help = (
        "Create, list or delete invoices in batch. "
        "--reference-date (ISO) picks the period that contains that date, which is what backfills "
        "need; without it today is used. "
        "Examples: 'invoices create --reference-date 2026-01-01', "
        "'invoices list --reference-date 2026-01-15', "
        "'invoices delete --reference-date 2026-01-01 --dry-run'."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "action", choices=[ACTION_CREATE, ACTION_LIST, ACTION_DELETE]
        )
        parser.add_argument(
            "--reference-date",
            help="ISO date of the period to work on, defaults to today",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Only report what would be deleted",
        )
        parser.add_argument(
            "--no-confirm",
            action="store_true",
            help="Don't ask for confirmation before deleting",
        )

    def handle(self, *args, **options):
        if not settings.INVOICE_MODULE_ENABLED:
            raise CommandError(
                "The invoice module is disabled (INVOICE_MODULE_ENABLED)."
            )
        reference_date = self._get_reference_date(options["reference_date"])
        action = options["action"]

        if action == ACTION_CREATE:
            self._warn_if_the_feature_is_off()
            self._create(reference_date=reference_date)
        elif action == ACTION_LIST:
            self._list(reference_date=reference_date)
        elif action == ACTION_DELETE:
            self._delete(
                reference_date=reference_date,
                dry_run=options["dry_run"],
                no_confirm=options["no_confirm"],
            )

    def _get_reference_date(self, value) -> datetime.date:
        if value is None:
            return get_today(cache={})
        try:
            return datetime.date.fromisoformat(value)
        except ValueError as error:
            raise CommandError(
                f"--reference-date must be an ISO date (YYYY-MM-DD), got '{value}'."
            ) from error

    def _warn_if_the_feature_is_off(self) -> None:
        if not get_parameter_value(key=ParameterKeys.INVOICE_ENABLED, cache={}):
            self.stdout.write(
                self.style.WARNING(
                    f"The parameter '{ParameterKeys.INVOICE_ENABLED}' is off: the invoices this "
                    f"command touches are not visible in the application."
                )
            )

    def _create(self, reference_date: datetime.date) -> None:
        batch_result = InvoiceBuilder.build_invoices_for_period(
            period_start=reference_date, period_end=reference_date, cache={}
        )

        self.stdout.write(
            f"Created {len(batch_result.created_invoices)} invoices for the period containing "
            f"{reference_date}."
        )
        for invoice in batch_result.created_invoices:
            self.stdout.write(f"  {invoice.number or '-'} {invoice.purpose}")
        for error in batch_result.errors:
            self.stdout.write(self.style.WARNING(f"  {error}"))

    def _list(self, reference_date: datetime.date) -> None:
        invoices = self._get_invoices_of_the_period(reference_date=reference_date)

        self.stdout.write(
            f"{invoices.count()} invoices in the period containing {reference_date}:"
        )
        for invoice in invoices:
            total_gross = sum(item.amount_gross for item in invoice.items.all())
            self.stdout.write(
                f"  {invoice.number or '-'} {invoice.purpose} {invoice.status} "
                f"{format_currency(total_gross)} EUR"
            )

    @transaction.atomic
    def _delete(
        self,
        reference_date: datetime.date,
        dry_run: bool,
        no_confirm: bool,
    ) -> None:
        invoices = self._get_invoices_of_the_period(reference_date=reference_date)
        invoice_count = invoices.count()

        if dry_run:
            self.stdout.write(
                f"Dry run: {invoice_count} invoices would be deleted for the period containing "
                f"{reference_date}."
            )
            return

        if not no_confirm:
            answer = input(
                f"Delete {invoice_count} invoices of the period containing {reference_date}? "
                f"Maybe do a backup first :) [y/N] "
            ).lower()
            if answer not in ["y", "yes"]:
                self.stdout.write("Aborting")
                return

        for invoice in invoices:
            InvoiceDeletedLogEntry().populate(
                model=invoice, user=invoice.member, actor=None
            ).save()
        invoices.delete()
        self.stdout.write(f"Deleted {invoice_count} invoices.")

    def _get_invoices_of_the_period(self, reference_date: datetime.date):
        return (
            Invoice.objects.filter(
                period_start__lte=reference_date, period_end__gte=reference_date
            )
            .prefetch_related("items")
            .order_by("member__last_name")
        )
