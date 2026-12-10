from django.db import models
from django.db.models import Q

from tapir.core.models import TapirModel
from tapir.log.models import ModelLogEntry
from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_DRAFT,
    INVOICE_TAX_CATEGORY_STANDARD,
    INVOICE_TAX_CATEGORY_ZERO_RATED,
    INVOICE_TAX_REGIME_STANDARD,
    OPTIONS_INVOICE_DOCUMENT_TYPE,
    OPTIONS_INVOICE_PURPOSE,
    OPTIONS_INVOICE_STATUS,
    OPTIONS_INVOICE_TAX_CATEGORY,
    OPTIONS_INVOICE_TAX_REGIME,
)
from tapir.payments.models import MemberCredit
from tapir.wirgarten.models import ExportedFile, GrowingPeriod, Member, Payment


class Invoice(TapirModel):
    """
    One invoice per member and settled period.

    The invoice is a read-only consumer of the existing payments: the item amounts are a snapshot
    taken when the invoice is created, so that rebuilding the payments (see ``rebuild_payment_history``
    and ``subscription_payments_rebuilder``) cannot invalidate an already created invoice.
    """

    member = models.ForeignKey(Member, on_delete=models.PROTECT)
    growing_period = models.ForeignKey(
        GrowingPeriod, on_delete=models.SET_NULL, null=True, blank=True
    )
    purpose = models.CharField(choices=OPTIONS_INVOICE_PURPOSE, max_length=32)
    document_type = models.CharField(
        choices=OPTIONS_INVOICE_DOCUMENT_TYPE,
        max_length=16,
        default=INVOICE_DOCUMENT_TYPE_INVOICE,
    )
    period_start = models.DateField()
    period_end = models.DateField()
    invoice_date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    # Only set once the invoice is created (drafts have no number yet), so the number has to be
    # nullable even though it is unique.
    number = models.CharField(max_length=64, unique=True, null=True, blank=True)
    status = models.CharField(
        choices=OPTIONS_INVOICE_STATUS, max_length=16, default=INVOICE_STATUS_DRAFT
    )
    pdf_file = models.ForeignKey(
        ExportedFile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice_pdf_files",
    )
    zugferd_file = models.ForeignKey(
        ExportedFile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice_zugferd_files",
    )
    tax_regime = models.CharField(
        max_length=16,
        choices=OPTIONS_INVOICE_TAX_REGIME,
        blank=True,
        default=INVOICE_TAX_REGIME_STANDARD,
    )
    tax_note = models.CharField(max_length=256, blank=True, default="")
    sent_at = models.DateTimeField(null=True, blank=True)
    # Only set on a credit note: the invoice whose amount it corrects (EN 16931 BT-25). SET_NULL:
    # deleting the corrected invoice must not delete the correction document.
    references_invoice = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="credit_notes",
    )

    class Meta:
        constraints = [
            # Only active regular invoices are unique per member, period and purpose. A cancelled
            # invoice and its replacement may coexist; the replacement is the only active one.
            models.UniqueConstraint(
                fields=["member", "period_start", "purpose"],
                condition=Q(document_type=INVOICE_DOCUMENT_TYPE_INVOICE)
                & ~Q(status=INVOICE_STATUS_CANCELLED),
                name="unique_invoice_member_period_start_purpose",
            ),
            models.UniqueConstraint(
                fields=["member", "period_start", "references_invoice"],
                condition=Q(
                    document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
                    references_invoice__isnull=False,
                ),
                name="unique_credit_note_member_period_reference",
            ),
            models.UniqueConstraint(
                fields=["member", "period_start"],
                condition=Q(
                    document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
                    references_invoice__isnull=True,
                ),
                name="unique_credit_note_without_reference_per_period",
            ),
        ]

    def __str__(self):
        return (
            f"{self.number or 'no number'}: {self.member}"
            f" ({self.period_start} - {self.period_end})"
        )


class InvoiceItem(TapirModel):
    """
    One position of an invoice. All amounts are snapshots taken when the invoice is created.
    """

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    # Only informative: the position keeps its own snapshot, so the link may be gone after the
    # payments were rebuilt. Never required to render the invoice.
    payment = models.ForeignKey(
        Payment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice_items",
    )
    member_credit = models.ForeignKey(
        MemberCredit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice_items",
    )
    product_name = models.CharField(max_length=256)
    period_text = models.CharField(max_length=256, blank=True, default="")
    kind = models.CharField(max_length=64, blank=True)
    quantity = models.DecimalField(decimal_places=2, max_digits=10)
    unit_price_net = models.DecimalField(decimal_places=2, max_digits=10)
    tax_rate = models.DecimalField(decimal_places=2, max_digits=5)
    tax_category = models.CharField(
        max_length=16,
        choices=OPTIONS_INVOICE_TAX_CATEGORY,
        blank=True,
        default="",
    )
    tax_exemption_reason = models.CharField(max_length=256, blank=True, default="")
    tax_exemption_reason_code = models.CharField(max_length=64, blank=True, default="")
    amount_net = models.DecimalField(decimal_places=2, max_digits=10)
    amount_gross = models.DecimalField(decimal_places=2, max_digits=10)

    @property
    def description(self) -> str:
        if self.period_text:
            return f"{self.product_name}, {self.period_text}"
        return self.product_name

    def __str__(self):
        return f"{self.description}: {self.amount_gross}"

    @property
    def effective_tax_category(self) -> str:
        """The stored category; rows without a category derive Z/S from the rate."""
        if self.tax_category:
            return self.tax_category
        if self.tax_rate == 0:
            return INVOICE_TAX_CATEGORY_ZERO_RATED
        return INVOICE_TAX_CATEGORY_STANDARD


class InvoiceCreatedLogEntry(ModelLogEntry):
    template_name = "invoice/log/invoice_created_log_entry.html"


class InvoiceDeletedLogEntry(ModelLogEntry):
    template_name = "invoice/log/invoice_deleted_log_entry.html"


class InvoiceCancelledLogEntry(ModelLogEntry):
    template_name = "invoice/log/invoice_cancelled_log_entry.html"


class InvoiceNumberSequence(TapirModel):
    """The number counter of one document type and year.

    The sequence only stores the counter. The number itself is rendered from the parameter when a
    document is created (``INVOICE_NUMBER_PATTERN``, credit notes:
    ``INVOICE_CREDIT_NOTE_NUMBER_PATTERN``), so changing the pattern affects only numbers that are
    assigned afterwards; numbers already stored on a document never change. Credit notes have their
    own pattern and therefore their own sequence, distinguishable by ``document_type``.
    """

    document_type = models.CharField(
        choices=OPTIONS_INVOICE_DOCUMENT_TYPE,
        max_length=16,
        default=INVOICE_DOCUMENT_TYPE_INVOICE,
    )
    year = models.PositiveSmallIntegerField()
    next_value = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["year", "document_type"],
                name="unique_invoice_number_sequence_year_document_type",
            ),
        ]

    def __str__(self):
        return f"{self.year}: {self.next_value}"
