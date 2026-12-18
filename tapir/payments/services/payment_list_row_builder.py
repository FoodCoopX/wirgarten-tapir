"""The rows of the payments list ("Zahlungen" and "Auszahlungen").

The list shows the individual payments and credit payouts, so that an administrator coming from an
invoice can see what stands behind a position: the invoice is only a snapshot, the payments are the
source. A credit appears as its payout Payment, enriched with the credit's purpose and comment.
"""

from decimal import Decimal
from urllib.parse import urlencode

from django.db.models import Min
from django.urls import reverse

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
)
from tapir.payments.config import PAYMENT_TYPE_CREDIT_PAYOUT
from tapir.payments.filters import get_payment_type_label
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import Payment, ProductType


def build_payment_list_queryset(kind: str):
    """The payments of one finance tab, with everything the row needs prefetched.

    "Zahlungen" shows the direct debits, "Auszahlungen" only the credit payouts; both exclude the
    other kind, so a row never mixes the two.
    """
    queryset = (
        Payment.objects.annotate(
            # The invoice number of the payment, for the "#" sort. A payment is billed by at most
            # one invoice, so the minimum is the number or NULL.
            invoice_number=Min("invoice_items__invoice__number"),
        ).select_related("mandate_ref__member", "transaction", "pickup_location")
        # The invoice of a payment, if it has one: a payment is billed by at most one invoice.
        .prefetch_related(
            "invoice_items__invoice", "member_credit__invoice_items__invoice"
        )
    )
    if kind == "payouts":
        queryset = queryset.filter(type=PAYMENT_TYPE_CREDIT_PAYOUT)
    else:
        queryset = queryset.exclude(type=PAYMENT_TYPE_CREDIT_PAYOUT)
    return queryset.order_by("-due_date", "type")


class PaymentListRowBuilder:
    def __init__(self, kind: str, cache: dict):
        self.kind = kind
        self.cache = cache

    def build_rows(self, payments: list[Payment]) -> list[dict]:
        product_type_ids_by_name = self._get_product_type_ids_by_name(payments)
        return [
            self._build_row(
                payment=payment,
                product_type_ids_by_name=product_type_ids_by_name,
            )
            for payment in payments
        ]

    def _build_row(self, payment: Payment, product_type_ids_by_name: dict) -> dict:
        amounts = self._get_amount_values(payment=payment)
        is_payout = payment.type == PAYMENT_TYPE_CREDIT_PAYOUT
        credit = getattr(payment, "member_credit", None) if is_payout else None
        contract_link = (
            None
            if is_payout
            else self._build_contract_link(
                payment=payment, product_type_ids_by_name=product_type_ids_by_name
            )
        )
        member = payment.mandate_ref.member
        return {
            "payment_id": payment.id,
            "member_display_name": member.get_display_name(),
            "member_url": member.get_absolute_url(),
            "due_date": payment.due_date,
            "export_month": (
                payment.transaction.month.strftime("%m/%Y")
                if payment.transaction
                else None
            ),
            "range_start": payment.subscription_payment_range_start,
            "range_end": payment.subscription_payment_range_end,
            "type_label": get_payment_type_label(payment.type),
            "purpose": (
                ""
                if credit is None or credit.purpose == credit.PLACEHOLDER_PURPOSE
                else credit.purpose
            ),
            "comment": credit.comment if credit else "",
            "invoices": [
                self._build_document_reference(invoice)
                for invoice in self._get_invoices(payment=payment)
            ],
            "credit_notes": [
                self._build_document_reference(credit_note)
                for credit_note in amounts["credit_notes"]
            ],
            "invoice_total": amounts["invoice_total"],
            "credit_total": amounts["credit_total"],
            "status": payment.status,
            "status_label": payment.get_status_display(),
            "mandate_reference": payment.mandate_ref.ref,
            "contract_links": [contract_link] if contract_link else [],
            "exported": payment.transaction_id is not None,
            "has_credit_note": bool(amounts["credit_notes"]),
            "credit": (
                None
                if credit is None
                else {
                    "id": credit.id,
                    "due_date": credit.due_date,
                    "amount": credit.amount,
                    "purpose": credit.purpose,
                    "comment": credit.comment,
                }
            ),
        }

    @staticmethod
    def _build_document_reference(document) -> dict:
        return {
            "id": document.id,
            "number": document.number,
            "url": reverse("invoice:invoice_preview", args=[document.id]),
        }

    @staticmethod
    def _get_invoices(payment: Payment) -> list:
        """All normal invoices that bill this payment (a split can produce two)."""
        invoices = {
            item.invoice
            for item in payment.invoice_items.all()
            if item.invoice.document_type == INVOICE_DOCUMENT_TYPE_INVOICE
        }
        return sorted(invoices, key=lambda invoice: invoice.number or "")

    @classmethod
    def _get_amount_values(cls, payment: Payment) -> dict:
        """The invoice and credit note amounts the payment list shows and sorts by."""
        invoice_items = list(payment.invoice_items.all())
        normal_items = [
            item
            for item in invoice_items
            if item.invoice.document_type == INVOICE_DOCUMENT_TYPE_INVOICE
        ]
        credit_note_items = [
            item
            for item in invoice_items
            if item.invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        ]
        invoice_total = sum(
            (item.amount_gross for item in normal_items), start=Decimal(0)
        )
        if payment.type == PAYMENT_TYPE_CREDIT_PAYOUT and not credit_note_items:
            credit_total = abs(payment.amount)
        else:
            # The credit note positions are negative; the list shows the refund as a positive
            # amount.
            credit_total = abs(
                sum((item.amount_gross for item in credit_note_items), start=Decimal(0))
            )
        credit_notes = sorted(
            {item.invoice for item in credit_note_items},
            key=lambda credit_note: credit_note.number or "",
        )
        return {
            "invoice_total": invoice_total,
            "credit_total": credit_total,
            "credit_note_number": (
                credit_notes[0].number or "" if credit_notes else ""
            ),
            "credit_notes": credit_notes,
        }

    @staticmethod
    def _get_product_type_ids_by_name(payments: list[Payment]) -> dict:
        """
        A product contract carries the product type name as its payment type.

        Resolved once per page instead of once per row, and only for the types that occur.
        """
        payment_types = {payment.type for payment in payments if payment.type}
        if not payment_types:
            return {}
        return {
            product_type.name: product_type.id
            for product_type in ProductType.objects.filter(name__in=payment_types)
        }

    def _build_contract_link(
        self, payment: Payment, product_type_ids_by_name: dict
    ) -> dict | None:
        """The contracts behind this payment, filtered by member, growing period and product type."""
        if payment.type == PAYMENT_TYPE_CREDIT_PAYOUT:
            return None

        product_type_id = product_type_ids_by_name.get(payment.type, "")
        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=(
                payment.subscription_payment_range_start or payment.due_date
            ),
            cache=self.cache,
        )
        parameters = {
            "member": payment.mandate_ref.member_id,
            "period": growing_period.id if growing_period else "",
            "product__type": product_type_id,
            "o": "",
        }
        return {
            "label": payment.type if product_type_id else None,
            "url": f"{reverse('wirgarten:subscription_list')}?{urlencode(parameters)}",
        }

    @classmethod
    def sort_payments(cls, payments: list[Payment], ordering: str) -> list[Payment]:
        """Sort the amount columns that exist only in the view, before pagination.

        ``invoice_total``, ``credit_total`` and the first credit note number are computed from the
        invoice items; SQL cannot order by them without duplicating the document rules. The
        filtered list is therefore materialized once for these sorts only.
        """
        descending = ordering.startswith("-")
        field = ordering.lstrip("-")

        def sort_key(payment: Payment):
            if field == "credit_purpose":
                credit = getattr(payment, "member_credit", None)
                value = "" if credit is None else credit.purpose
            else:
                value = cls._get_amount_values(payment=payment)[field]
            return value.casefold() if isinstance(value, str) else value

        return sorted(payments, key=sort_key, reverse=descending)
