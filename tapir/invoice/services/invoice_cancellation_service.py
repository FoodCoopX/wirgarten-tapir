from django.db import transaction
from django.utils.text import Truncator

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.models import (
    Invoice,
    InvoiceCancelledLogEntry,
    InvoiceCreatedLogEntry,
    InvoiceDeletedLogEntry,
    InvoiceItem,
)
from tapir.invoice.services.invoice_number_service import InvoiceNumberService
from tapir.wirgarten.utils import get_today

DELETE_BLOCK_REASON_SENT = "invoice_sent"
DELETE_BLOCK_REASON_CREDIT_NOTE = "invoice_has_credit_note"
DELETE_BLOCK_REASON_CANCELLATION_CREDIT_NOTE = "invoice_cancellation_credit_note"
CANCEL_BLOCK_REASON_CANCELLED = "invoice_cancelled"
CANCEL_BLOCK_REASON_CREDIT_NOTE = "invoice_is_credit_note"
CANCEL_BLOCK_REASON_HAS_CREDIT_NOTE = "invoice_has_credit_note"

MAX_LENGTH_OF_ITEM_DESCRIPTION = 256


class InvoiceCannotBeCancelled(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class InvoiceCannotBeDeleted(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class InvoiceCancellationService:
    """Decides whether a document is deleted or cancelled and documents a cancellation.

    Only regular invoices are cancellable. A cancelled document cannot be cancelled again; it may
    be deleted while it was never sent and has no credit note. Sent documents are kept and
    cancelled. A cancellation optionally creates a credit note that reverses every position.
    """

    @classmethod
    def get_deletion_block_reason(cls, invoice: Invoice) -> str | None:
        if invoice.status == INVOICE_STATUS_SENT or invoice.sent_at is not None:
            return DELETE_BLOCK_REASON_SENT
        if invoice.credit_notes.exists():
            return DELETE_BLOCK_REASON_CREDIT_NOTE
        if (
            invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
            and invoice.references_invoice_id is not None
            and invoice.references_invoice.status == INVOICE_STATUS_CANCELLED
        ):
            return DELETE_BLOCK_REASON_CANCELLATION_CREDIT_NOTE
        return None

    @classmethod
    def can_delete(cls, invoice: Invoice) -> bool:
        return cls.get_deletion_block_reason(invoice) is None

    @classmethod
    def get_cancellation_block_reason(cls, invoice: Invoice) -> str | None:
        if invoice.document_type != INVOICE_DOCUMENT_TYPE_INVOICE:
            return CANCEL_BLOCK_REASON_CREDIT_NOTE
        if invoice.status == INVOICE_STATUS_CANCELLED:
            return CANCEL_BLOCK_REASON_CANCELLED
        if invoice.credit_notes.exists():
            return CANCEL_BLOCK_REASON_HAS_CREDIT_NOTE
        return None

    @classmethod
    @transaction.atomic
    def delete(cls, invoice: Invoice, cache: dict) -> None:
        block_reason = cls.get_deletion_block_reason(invoice)
        if block_reason is not None:
            raise InvoiceCannotBeDeleted(block_reason)
        InvoiceDeletedLogEntry().populate(
            model=invoice, user=invoice.member, actor=None
        ).save()
        invoice.delete()

    @classmethod
    @transaction.atomic
    def cancel(
        cls, invoice: Invoice, create_credit_note: bool, cache: dict, actor=None
    ) -> Invoice | None:
        """Cancels the document and optionally creates the credit note correcting it.

        A cancelled document cannot be cancelled again; a credit note already documents the
        correction, so no second one is added.
        """
        block_reason = cls.get_cancellation_block_reason(invoice)
        if block_reason is not None:
            raise InvoiceCannotBeCancelled(block_reason)

        invoice.status = INVOICE_STATUS_CANCELLED
        invoice.save(update_fields=["status", "updated_at"])
        InvoiceCancelledLogEntry().populate(
            model=invoice, user=invoice.member, actor=actor
        ).save()

        if not create_credit_note or invoice.credit_notes.exists():
            return None

        credit_note = cls._create_cancellation_credit_note(invoice=invoice, cache=cache)
        InvoiceCreatedLogEntry().populate(
            model=credit_note, user=credit_note.member, actor=actor
        ).save()
        return credit_note

    @classmethod
    def _create_cancellation_credit_note(cls, invoice: Invoice, cache: dict) -> Invoice:
        invoice_date = get_today(cache=cache)
        credit_note = Invoice.objects.create(
            member=invoice.member,
            growing_period=invoice.growing_period,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=invoice,
            period_start=invoice.period_start,
            period_end=invoice.period_end,
            invoice_date=invoice_date,
            number=InvoiceNumberService.get_next_number(
                document_date=invoice_date,
                cache=cache,
                document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            ),
            tax_regime=invoice.tax_regime,
            tax_note=invoice.tax_note,
            status=INVOICE_STATUS_CREATED,
        )
        InvoiceItem.objects.bulk_create(
            [
                cls._build_cancellation_item(
                    credit_note=credit_note, original_invoice=invoice, item=item
                )
                for item in invoice.items.all()
            ]
        )
        return credit_note

    @classmethod
    def _build_cancellation_item(
        cls, credit_note: Invoice, original_invoice: Invoice, item: InvoiceItem
    ) -> InvoiceItem:
        cancelled_item = InvoiceItem(
            invoice=credit_note,
            payment=None,
            member_credit=None,
            product_name=Truncator(
                f"Storno zu {original_invoice.number or original_invoice.id}: "
                f"{item.product_name}"
            ).chars(MAX_LENGTH_OF_ITEM_DESCRIPTION, truncate="…"),
            period_text=item.period_text,
            kind=item.kind,
            quantity=item.quantity,
            unit_price_net=-item.unit_price_net,
            tax_rate=item.tax_rate,
            amount_net=-item.amount_net,
            amount_gross=-item.amount_gross,
        )
        # The VAT classification is optional on the model; copy it whenever it is present.
        for field in (
            "tax_category",
            "tax_exemption_reason",
            "tax_exemption_reason_code",
        ):
            if hasattr(item, field):
                setattr(cancelled_item, field, getattr(item, field))
        return cancelled_item
