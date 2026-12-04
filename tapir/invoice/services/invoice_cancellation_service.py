from django.db import transaction

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_log_service import InvoiceLogService
from tapir.invoice.services.invoice_number_service import InvoiceNumberService
from tapir.wirgarten.utils import get_today

DELETE_BLOCK_REASON_SENT = "invoice_sent"
DELETE_BLOCK_REASON_CANCELLED = "invoice_cancelled"
DELETE_BLOCK_REASON_CREDIT_NOTE = "invoice_has_credit_note"

MAX_LENGTH_OF_ITEM_DESCRIPTION = 256


class InvoiceCancellationService:
    """Decides whether a document is deleted or cancelled and documents a cancellation.

    Only a draft or created document without a credit note may be deleted. Every sent or already
    cancelled document is kept: it stays visible, ``sent_at`` stays as it was, and the cancellation
    can be documented by a credit note that reverses every position.
    """

    @classmethod
    def get_deletion_block_reason(cls, invoice: Invoice) -> str | None:
        if invoice.status == INVOICE_STATUS_SENT:
            return DELETE_BLOCK_REASON_SENT
        if invoice.status == INVOICE_STATUS_CANCELLED:
            return DELETE_BLOCK_REASON_CANCELLED
        if invoice.credit_notes.exists():
            return DELETE_BLOCK_REASON_CREDIT_NOTE
        return None

    @classmethod
    def can_delete(cls, invoice: Invoice) -> bool:
        return cls.get_deletion_block_reason(invoice) is None

    @classmethod
    @transaction.atomic
    def cancel(
        cls, invoice: Invoice, create_credit_note: bool, cache: dict, actor=None
    ) -> Invoice | None:
        """Cancels the document and optionally creates the credit note correcting it.

        An existing credit note already documents the correction, so no second one is added.
        """
        invoice.status = INVOICE_STATUS_CANCELLED
        invoice.save(update_fields=["status", "updated_at"])
        InvoiceLogService.log_cancelled(invoice=invoice, actor=actor)

        if not create_credit_note or invoice.credit_notes.exists():
            return None

        credit_note = cls._create_cancellation_credit_note(invoice=invoice, cache=cache)
        InvoiceLogService.log_created(invoice=credit_note, actor=actor)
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
            description=cls._build_cancellation_description(
                invoice=original_invoice, description=item.description
            ),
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

    @classmethod
    def _build_cancellation_description(cls, invoice: Invoice, description: str) -> str:
        text = f"Storno zu {invoice.number or invoice.id}: {description}"
        if len(text) <= MAX_LENGTH_OF_ITEM_DESCRIPTION:
            return text
        return text[: MAX_LENGTH_OF_ITEM_DESCRIPTION - 1] + "…"
