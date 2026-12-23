"""Batch access to invoices: create, list, delete and cancel.

It uses the same services as the API, so there is no second code path to keep in sync.
``--reference-date`` is what makes backfills possible: the services work on the period
that contains that date, so a past month is generated exactly like the current one.
A document that has been sent or that a credit note corrects cannot be deleted; it is cancelled
instead, optionally with a credit note that reverses every position.

Examples
--------

    manage.py invoices create --reference-date 2026-01-01
    manage.py invoices list --reference-date 2026-01-15
    manage.py invoices delete --reference-date 2026-01-01 --dry-run
    manage.py invoices cancel --reference-date 2026-01-01 --create-credit-note
"""

import datetime

from django.conf import settings
from django.core.management import BaseCommand, CommandError
from django.db import transaction

from tapir.configuration.parameter import get_parameter_value
from tapir.invoice.config import INVOICE_DOCUMENT_TYPE_INVOICE
from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_builder import InvoiceBuilder
from tapir.invoice.services.invoice_cancellation_service import (
    InvoiceCancellationService,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import format_currency, get_today

ACTION_CREATE = "create"
ACTION_LIST = "list"
ACTION_DELETE = "delete"
ACTION_CANCEL = "cancel"


class Command(BaseCommand):
    help = (
        "Create, list, delete or cancel invoices in batch. "
        "--reference-date (ISO) picks the period that contains that date, which is what backfills "
        "need; without it today is used. "
        "Examples: 'invoices create --reference-date 2026-01-01', "
        "'invoices list --reference-date 2026-01-15', "
        "'invoices delete --reference-date 2026-01-01 --dry-run', "
        "'invoices cancel --reference-date 2026-01-01 --create-credit-note'."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "action",
            choices=[ACTION_CREATE, ACTION_LIST, ACTION_DELETE, ACTION_CANCEL],
        )
        parser.add_argument(
            "--reference-date",
            help="ISO date of the period to work on, defaults to today",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Only report what would be deleted or cancelled",
        )
        parser.add_argument(
            "--no-confirm",
            action="store_true",
            help="Don't ask for confirmation before deleting",
        )
        parser.add_argument(
            "--create-credit-note",
            action="store_true",
            help="Cancel with a credit note that reverses every position",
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
        elif action == ACTION_CANCEL:
            self._cancel(
                reference_date=reference_date,
                dry_run=options["dry_run"],
                create_credit_note=options["create_credit_note"],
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
        invoices = list(
            self._get_invoices_of_the_period(
                reference_date=reference_date,
                document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            )
        )
        self._raise_if_a_document_cannot_be_deleted(
            invoices=invoices, reference_date=reference_date
        )

        if dry_run:
            self.stdout.write(
                f"Dry run: {len(invoices)} invoices would be deleted for the period containing "
                f"{reference_date}."
            )
            return

        if not no_confirm:
            answer = input(
                f"Delete {len(invoices)} invoices of the period containing {reference_date}? "
                f"Maybe do a backup first :) [y/N] "
            ).lower()
            if answer not in ["y", "yes"]:
                self.stdout.write("Aborting")
                return

        cache = {}
        for invoice in invoices:
            InvoiceCancellationService.delete(invoice=invoice, cache=cache)
        self.stdout.write(f"Deleted {len(invoices)} invoices.")

    @transaction.atomic
    def _cancel(
        self,
        reference_date: datetime.date,
        dry_run: bool,
        create_credit_note: bool,
    ) -> None:
        invoices = list(
            self._get_invoices_of_the_period(
                reference_date=reference_date,
                document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            )
        )

        cancellable = [
            invoice
            for invoice in invoices
            if InvoiceCancellationService.get_cancellation_block_reason(invoice) is None
        ]
        skipped = len(invoices) - len(cancellable)

        if dry_run:
            with_credit_note = (
                " with a cancellation credit note" if create_credit_note else ""
            )
            self.stdout.write(
                f"Dry run: {len(cancellable)} invoices would be cancelled{with_credit_note} "
                f"for the period containing {reference_date}; {skipped} already cancelled or "
                f"credited invoices would be skipped. Cancelling can create a payout for "
                f"already exported payments."
            )
            return

        cache = {}
        for invoice in cancellable:
            InvoiceCancellationService.cancel(
                invoice=invoice,
                create_credit_note=create_credit_note,
                cache=cache,
            )
        self.stdout.write(f"Cancelled {len(cancellable)} invoices.")
        if skipped > 0:
            self.stdout.write(
                self.style.WARNING(
                    f"Skipped {skipped} already cancelled or credited invoices."
                )
            )

    def _raise_if_a_document_cannot_be_deleted(
        self, invoices: list[Invoice], reference_date: datetime.date
    ) -> None:
        blocked = [
            invoice
            for invoice in invoices
            if not InvoiceCancellationService.can_delete(invoice)
        ]
        if len(blocked) == 0:
            return

        numbers = ", ".join(invoice.number or invoice.id for invoice in blocked)
        raise CommandError(
            f"{len(blocked)} of {len(invoices)} invoices of the period containing "
            f"{reference_date} cannot be deleted ({numbers}). Sent invoices, invoices with a "
            f"credit note, cancellation credit notes and invoices with exported payments "
            f"cannot be deleted; use 'invoices cancel' to cancel a sent invoice."
        )

    def _get_invoices_of_the_period(
        self, reference_date: datetime.date, document_type: str | None = None
    ):
        queryset = Invoice.objects.filter(
            period_start__lte=reference_date, period_end__gte=reference_date
        )
        if document_type is not None:
            queryset = queryset.filter(document_type=document_type)
        return queryset.prefetch_related("items").order_by("member__last_name")
