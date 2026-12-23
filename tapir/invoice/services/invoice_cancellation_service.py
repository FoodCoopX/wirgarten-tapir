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
from tapir.invoice.services.invoice_mail_sender import InvoiceMailSender
from tapir.invoice.services.invoice_number_service import InvoiceNumberService
from tapir.invoice.services.invoice_payment_settlement_service import (
    SETTLEMENT_BLOCK_REASON_PAYMENT_EXPORTED,
    SETTLEMENT_BLOCK_REASON_PAYMENT_SHARED,
    InvoicePaymentSettlementService,
    InvoiceSettlementBlocked,
    PaymentSettlementPlan,
)
from tapir.wirgarten.utils import get_today

DELETE_BLOCK_REASON_SENT = "invoice_sent"
DELETE_BLOCK_REASON_CREDIT_NOTE = "invoice_has_credit_note"
DELETE_BLOCK_REASON_CANCELLATION_CREDIT_NOTE = "invoice_cancellation_credit_note"
DELETE_BLOCK_REASON_PAYMENT_EXPORTED = SETTLEMENT_BLOCK_REASON_PAYMENT_EXPORTED
DELETE_BLOCK_REASON_PAYMENT_SHARED = SETTLEMENT_BLOCK_REASON_PAYMENT_SHARED
CANCEL_BLOCK_REASON_CANCELLED = "invoice_cancelled"
CANCEL_BLOCK_REASON_CREDIT_NOTE = "invoice_is_credit_note"
CANCEL_BLOCK_REASON_HAS_CREDIT_NOTE = "invoice_has_credit_note"
CANCEL_BLOCK_REASON_PAYMENT_SHARED = SETTLEMENT_BLOCK_REASON_PAYMENT_SHARED
CANCEL_BLOCK_REASON_REFUND_NEEDS_CREDIT_NOTE = "invoice_refund_requires_credit_note"

MAX_LENGTH_OF_ITEM_DESCRIPTION = 256


class InvoiceCannotBeCancelled(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class InvoiceCannotBeDeleted(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class InvoiceRefundRequiresCreditNote(Exception):
    code = CANCEL_BLOCK_REASON_REFUND_NEEDS_CREDIT_NOTE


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
        if invoice.document_type == INVOICE_DOCUMENT_TYPE_INVOICE:
            return InvoicePaymentSettlementService.get_block_reason(
                invoice, for_delete=True
            )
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
        return InvoicePaymentSettlementService.get_block_reason(
            invoice, for_delete=False
        )

    @classmethod
    @transaction.atomic
    def delete(cls, invoice: Invoice, cache: dict) -> None:
        block_reason = cls.get_deletion_block_reason(invoice)
        if block_reason is not None:
            raise InvoiceCannotBeDeleted(block_reason)

        if invoice.document_type == INVOICE_DOCUMENT_TYPE_INVOICE:
            try:
                plan = InvoicePaymentSettlementService.build_plan(invoice, cache or {})
            except InvoiceSettlementBlocked as error:
                raise InvoiceCannotBeDeleted(error.code) from error
            if plan.refund_total > 0:
                raise InvoiceCannotBeDeleted(DELETE_BLOCK_REASON_PAYMENT_EXPORTED)
            InvoicePaymentSettlementService.apply(plan)

        InvoiceDeletedLogEntry().populate(
            model=invoice, user=invoice.member, actor=None
        ).save()
        invoice.delete()

    @classmethod
    @transaction.atomic
    def cancel(
        cls,
        invoice: Invoice,
        create_credit_note: bool,
        cache: dict,
        actor=None,
        handle_payments: bool = True,
    ) -> Invoice | None:
        """Cancels the document and optionally creates the credit note correcting it.

        A cancelled document cannot be cancelled again; a credit note already documents the
        correction, so no second one is added. Unexported payments are deleted or reduced;
        exported payments are refunded through a MemberCredit and its payout.
        """
        block_reason = cls.get_cancellation_block_reason(invoice)
        if block_reason is not None:
            raise InvoiceCannotBeCancelled(block_reason)

        plan = cls._build_cancellation_plan(
            invoice=invoice,
            cache=cache,
            create_credit_note=create_credit_note,
            handle_payments=handle_payments,
        )

        invoice.status = INVOICE_STATUS_CANCELLED
        invoice.save(update_fields=["status", "updated_at"])
        InvoiceCancelledLogEntry().populate(
            model=invoice, user=invoice.member, actor=actor
        ).save()

        credit_note = cls._create_credit_note_with_refund(
            invoice=invoice,
            plan=plan,
            create_credit_note=create_credit_note,
            actor=actor,
            cache=cache,
        )

        if credit_note is not None:
            InvoiceCreatedLogEntry().populate(
                model=credit_note, user=credit_note.member, actor=actor
            ).save()
            # The storno goes out like a regular invoice mail. The nightly run deliberately skips
            # cancellation credit notes, so the admin cancellation action is the only channel that
            # mails them; without this call the member would never see the correction.
            InvoiceMailSender.send_invoice_mail(invoice=credit_note, cache=cache)
        if plan is not None:
            InvoicePaymentSettlementService.apply(plan)
        return credit_note

    @classmethod
    def _build_cancellation_plan(
        cls,
        invoice: Invoice,
        cache: dict,
        create_credit_note: bool,
        handle_payments: bool,
    ) -> PaymentSettlementPlan | None:
        if not handle_payments:
            return None
        try:
            plan = InvoicePaymentSettlementService.build_plan(invoice, cache)
        except InvoiceSettlementBlocked as error:
            raise InvoiceCannotBeCancelled(error.code) from error
        if plan.refund_total > 0 and not create_credit_note:
            raise InvoiceRefundRequiresCreditNote()
        return plan

    @classmethod
    def _create_credit_note_with_refund(
        cls,
        invoice: Invoice,
        plan: PaymentSettlementPlan | None,
        create_credit_note: bool,
        actor,
        cache: dict,
    ) -> Invoice | None:
        if not create_credit_note or invoice.credit_notes.exists():
            return None
        refund_credit = None
        if plan is not None and plan.refund_total > 0:
            refund_credit = InvoicePaymentSettlementService.create_refund_credit(
                invoice=invoice,
                amount=plan.refund_total,
                actor=actor,
                cache=cache,
            )
        return cls._create_cancellation_credit_note(
            invoice=invoice,
            cache=cache,
            refund_credit=refund_credit,
            refunded_item_ids=(plan.refunded_item_ids if plan is not None else None),
        )

    @classmethod
    def _create_cancellation_credit_note(
        cls,
        invoice: Invoice,
        cache: dict,
        refund_credit=None,
        refunded_item_ids: set[str] | None = None,
    ) -> Invoice:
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
                    credit_note=credit_note,
                    original_invoice=invoice,
                    item=item,
                    member_credit=(
                        refund_credit
                        if refunded_item_ids is not None
                        and item.id in refunded_item_ids
                        else None
                    ),
                )
                for item in invoice.items.all()
            ]
        )
        return credit_note

    @classmethod
    def _build_cancellation_item(
        cls,
        credit_note: Invoice,
        original_invoice: Invoice,
        item: InvoiceItem,
        member_credit=None,
    ) -> InvoiceItem:
        cancelled_item = InvoiceItem(
            invoice=credit_note,
            payment=None,
            member_credit=member_credit,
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
