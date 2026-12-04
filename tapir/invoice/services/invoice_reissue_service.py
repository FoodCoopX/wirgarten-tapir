from dataclasses import dataclass

from django.db import transaction

from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_STATUS_CANCELLED,
)
from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_builder import InvoiceBuilder, InvoicePeriod
from tapir.invoice.services.invoice_cancellation_service import (
    InvoiceCancellationService,
)
from tapir.invoice.services.invoice_tax_service import InvoiceTaxService
from tapir.wirgarten.models import Payment
from tapir.wirgarten.utils import get_today

REISSUE_BLOCK_REASON_NO_PAYMENTS = "invoice_has_no_payments"
REISSUE_BLOCK_REASON_NO_ITEMS = "invoice_has_no_rebuildable_items"
REISSUE_BLOCK_REASON_PURPOSE_CONFLICT = "invoice_purpose_conflict"
REISSUE_BLOCK_REASON_AMBIGUOUS_PURPOSE = "invoice_reissue_ambiguous"
REISSUE_BLOCK_REASON_INVALID_CONFIGURATION = "invoice_reissue_invalid_configuration"


@dataclass(frozen=True)
class InvoiceReissueBlocked(Exception):
    code: str

    def __str__(self):
        return self.code


class InvoiceReissueService:
    """Rebuilds one selected invoice from its payments with the current configuration.

    Only the selected document is rebuilt, never the whole member period. The old document is
    deleted while it was never sent; otherwise it is kept as cancelled. The replacement gets the
    current purpose, a new number, today as invoice date and the old due date.
    """

    @classmethod
    def get_block_reason(cls, invoice: Invoice) -> str | None:
        cancellation_reason = InvoiceCancellationService.get_cancellation_block_reason(
            invoice
        )
        if cancellation_reason is not None:
            return cancellation_reason
        if invoice.purpose == INVOICE_PURPOSE_CREDITS:
            return REISSUE_BLOCK_REASON_NO_PAYMENTS
        if not invoice.items.filter(payment__isnull=False).exists():
            return REISSUE_BLOCK_REASON_NO_PAYMENTS
        return None

    @classmethod
    @transaction.atomic
    def reissue(
        cls,
        invoice: Invoice,
        create_credit_note: bool,
        cache: dict,
        actor=None,
    ) -> tuple[Invoice | None, Invoice]:
        block_reason = cls.get_block_reason(invoice)
        if block_reason is not None:
            raise InvoiceReissueBlocked(block_reason)

        InvoiceTaxService.validate_configuration(cache=cache)

        member = invoice.member
        period = InvoicePeriod(start=invoice.period_start, end=invoice.period_end)
        payments = cls._get_linked_payments(invoice)
        if len(payments) == 0:
            raise InvoiceReissueBlocked(REISSUE_BLOCK_REASON_NO_PAYMENTS)

        purpose, items = cls._find_replacement(
            member=member,
            period=period,
            payments=payments,
            invoice=invoice,
            cache=cache,
        )
        cancelled = cls._cancel_or_delete(
            invoice=invoice,
            create_credit_note=create_credit_note,
            cache=cache,
            actor=actor,
        )

        replacement, created = InvoiceBuilder.build_invoice(
            member=member,
            purpose=purpose,
            period=period,
            invoice_date=get_today(cache=cache),
            due_date=invoice.due_date,
            cache=cache,
            items=items,
            ignore_invoice=invoice,
        )
        if replacement is None or not created:
            raise InvoiceReissueBlocked(REISSUE_BLOCK_REASON_PURPOSE_CONFLICT)

        return cancelled, replacement

    @staticmethod
    def _get_linked_payments(invoice: Invoice) -> list[Payment]:
        return list(
            Payment.objects.filter(invoice_items__invoice=invoice)
            .select_related("mandate_ref", "pickup_location")
            .distinct()
            .order_by("id")
        )

    @classmethod
    def _find_replacement(
        cls,
        member,
        period: InvoicePeriod,
        payments: list[Payment],
        invoice: Invoice,
        cache: dict,
    ) -> tuple[str, list]:
        candidates = [
            purpose
            for purpose in InvoiceBuilder.get_purposes(
                member=member, period_start=period.start, cache=cache
            )
            if purpose != INVOICE_PURPOSE_CREDITS
        ]

        matches: list[tuple[str, list]] = []
        conflicts: list[str] = []
        for purpose in candidates:
            try:
                items = InvoiceBuilder.build_items_for_payments(
                    member=member,
                    purpose=purpose,
                    period=period,
                    cache=cache,
                    payments=payments,
                    only_uninvoiced=False,
                )
            except TapirImproperlyConfigured as error:
                raise InvoiceReissueBlocked(
                    REISSUE_BLOCK_REASON_INVALID_CONFIGURATION
                ) from error
            if len(items) == 0:
                continue
            if cls._has_active_invoice(
                member=member,
                purpose=purpose,
                period_start=period.start,
                invoice=invoice,
            ):
                conflicts.append(purpose)
                continue
            matches.append((purpose, items))

        if len(matches) > 1:
            raise InvoiceReissueBlocked(REISSUE_BLOCK_REASON_AMBIGUOUS_PURPOSE)
        if len(matches) == 0:
            if len(conflicts) > 0:
                raise InvoiceReissueBlocked(REISSUE_BLOCK_REASON_PURPOSE_CONFLICT)
            raise InvoiceReissueBlocked(REISSUE_BLOCK_REASON_NO_ITEMS)
        return matches[0]

    @classmethod
    def _cancel_or_delete(
        cls, invoice: Invoice, create_credit_note: bool, cache: dict, actor=None
    ) -> Invoice | None:
        if InvoiceCancellationService.can_delete(invoice):
            invoice.delete()
            return None
        return InvoiceCancellationService.cancel(
            invoice=invoice,
            create_credit_note=create_credit_note,
            cache=cache,
            actor=actor,
            handle_payments=False,
        )

    @classmethod
    def _has_active_invoice(
        cls,
        member,
        purpose: str,
        period_start,
        invoice: Invoice,
    ) -> bool:
        return (
            Invoice.objects.filter(
                member=member,
                purpose=purpose,
                period_start=period_start,
                document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            )
            .exclude(id=invoice.id)
            .exclude(status=INVOICE_STATUS_CANCELLED)
            .exists()
        )
