"""The rows of the admin invoice list ("Rechnungen" and "Gutschriften").

The list shows one row per document, with its positions, the contracts behind them and the actions
that may run on it. Everything the row needs is computed once per page: the product type ids are
resolved for the whole page, the mailable flag per document.
"""

from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlencode

from django.db.models import Count, Q, Sum
from django.urls import reverse

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
)
from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_cancellation_service import (
    InvoiceCancellationService,
)
from tapir.invoice.services.invoice_mail_sender import InvoiceMailSender
from tapir.invoice.services.invoice_reissue_service import InvoiceReissueService
from tapir.wirgarten.models import ProductType
from tapir.wirgarten.utils import get_today


def build_invoice_admin_list_queryset():
    return (
        Invoice.objects.annotate(
            invoice_total=Sum(
                "items__amount_gross",
                filter=Q(document_type=INVOICE_DOCUMENT_TYPE_INVOICE),
            ),
            credit_note_total=Sum(
                "items__amount_gross",
                filter=Q(document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE),
            ),
            item_count=Count("items", distinct=True),
        )
        .select_related("member", "growing_period")
        .prefetch_related("items__payment", "credit_notes")
        .order_by("-period_start", "member__last_name")
    )


class InvoiceAdminListRowBuilder:
    def __init__(self, cache: dict):
        self.cache = cache

    def build_rows(self, invoices: list[Invoice]) -> list[dict]:
        product_type_ids_by_name = self._get_product_type_ids_by_name(invoices)
        today = get_today(cache=self.cache)
        return [
            self._build_row(
                invoice=invoice,
                product_type_ids_by_name=product_type_ids_by_name,
                today=today,
            )
            for invoice in invoices
        ]

    def _build_row(
        self, invoice: Invoice, product_type_ids_by_name: dict, today
    ) -> dict:
        items = list(invoice.items.all())
        is_credit_note = invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        return {
            "invoice_id": invoice.id,
            "number": invoice.number,
            "document_url": reverse("invoice:invoice_preview", args=[invoice.id]),
            "member_display_name": invoice.member.get_display_name(),
            "member_url": invoice.member.get_absolute_url(),
            "invoice_date": invoice.invoice_date,
            "sent_at": invoice.sent_at,
            "status": invoice.status,
            "status_label": invoice.get_status_display(),
            "purpose": invoice.purpose,
            "period_start": invoice.period_start,
            "period_end": invoice.period_end,
            "is_credit_note": is_credit_note,
            "deletable": InvoiceCancellationService.can_delete(invoice),
            "cancellable": (
                InvoiceCancellationService.get_cancellation_block_reason(invoice)
                is None
            ),
            "reissuable": InvoiceReissueService.get_block_reason(invoice) is None,
            "mailable": InvoiceMailSender.is_mailable(
                invoice=invoice, cache=self.cache, reference_date=today
            ),
            "has_credit_note": bool(invoice.credit_notes.all()),
            "invoice_amount": (
                None if is_credit_note else invoice.invoice_total or Decimal(0)
            ),
            "credit_note_amount": (
                abs(invoice.credit_note_total or Decimal(0)) if is_credit_note else None
            ),
            "items": [
                {
                    "description": item.description,
                    "quantity": item.quantity,
                    "unit_price_gross": self._get_unit_price_gross(item=item),
                    "payments_url": self._build_payments_url(
                        invoice=invoice, item=item
                    ),
                }
                for item in items
            ],
            "contract_links": self._build_contract_links(
                invoice=invoice,
                items=items,
                product_type_ids_by_name=product_type_ids_by_name,
            ),
        }

    @staticmethod
    def _get_unit_price_gross(item) -> Decimal:
        if not item.quantity:
            return Decimal(0)
        return (item.unit_price_net * (1 + item.tax_rate / 100)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    @staticmethod
    def _get_product_type_ids_by_name(invoices: list[Invoice]) -> dict:
        """
        A position carries the payment type, which is the product type name for product contracts.

        Resolved once per page instead of once per position, and only for the types that actually
        appear.
        """
        payment_types = {
            item.payment.type
            for invoice in invoices
            for item in invoice.items.all()
            if item.payment is not None
        }
        if not payment_types:
            return {}
        return {
            product_type.name: product_type.id
            for product_type in ProductType.objects.filter(name__in=payment_types)
        }

    @classmethod
    def _build_contract_links(
        cls, invoice: Invoice, items: list, product_type_ids_by_name: dict
    ) -> list[dict]:
        """
        The links to the contract list of that member, filtered by member and period.

        One link per billed product type: a product contract carries the product type name as its
        payment type, and the variant is not part of the invoice snapshot - so the link shows every
        variant of that product type instead of guessing one. An invoice without a resolvable
        product type (coop shares, credits, a deleted payment) still links to the member's contracts
        of that period.
        """
        links: dict[str, str | None] = {}
        for item in items:
            payment_type = item.payment.type if item.payment is not None else None
            product_type_id = product_type_ids_by_name.get(payment_type, "")
            links.setdefault(
                cls._build_contract_url(
                    invoice=invoice, product_type_id=product_type_id
                ),
                payment_type if product_type_id else None,
            )
        if not links:
            links[cls._build_contract_url(invoice=invoice, product_type_id="")] = None
        return [{"label": label, "url": url} for url, label in links.items()]

    @staticmethod
    def _build_contract_url(invoice: Invoice, product_type_id: str) -> str:
        parameters = {
            "member": invoice.member_id,
            "period": invoice.growing_period_id or "",
            "product__type": product_type_id,
            "o": "",
        }
        return f"{reverse('wirgarten:subscription_list')}?{urlencode(parameters)}"

    @staticmethod
    def _build_payments_url(invoice: Invoice, item) -> str:
        """The payments behind this position, filtered by member, period, month and payment type.

        The invoice is only a snapshot of the payments: the payments list is where an administrator
        sees what the position is made of and which export it ended up in.
        """
        parameters = {
            "member": invoice.member_id,
            "period": invoice.growing_period_id or "",
            # The payments list filters by the month of the due date, so the position shows only
            # the payments of the invoice's month.
            "month": invoice.period_start.month,
            "type": item.payment.type if item.payment is not None else "",
        }
        return f"{reverse('payments:payment_list')}?{urlencode(parameters)}"
