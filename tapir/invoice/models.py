from django.db import models

from tapir.core.models import TapirModel
from tapir.log.models import ModelLogEntry
from tapir.invoice.config import (
    INVOICE_STATUS_DRAFT,
    OPTIONS_INVOICE_PURPOSE,
    OPTIONS_INVOICE_STATUS,
)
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
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["member", "period_start", "purpose"],
                name="unique_invoice_member_period_start_purpose",
            ),
        ]

    def __str__(self):
        return f"{self.number or 'no number'}: {self.member} ({self.period_start} - {self.period_end})"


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
    product_name = models.CharField(max_length=256)
    period_text = models.CharField(max_length=256, blank=True, default="")
    kind = models.CharField(max_length=64, blank=True)
    quantity = models.DecimalField(decimal_places=2, max_digits=10)
    unit_price_net = models.DecimalField(decimal_places=2, max_digits=10)
    tax_rate = models.DecimalField(decimal_places=2, max_digits=5)
    amount_net = models.DecimalField(decimal_places=2, max_digits=10)
    amount_gross = models.DecimalField(decimal_places=2, max_digits=10)

    @property
    def description(self) -> str:
        if self.period_text:
            return f"{self.product_name}, {self.period_text}"
        return self.product_name

    def __str__(self):
        return f"{self.description}: {self.amount_gross}"


class InvoiceCreatedLogEntry(ModelLogEntry):
    template_name = "invoice/log/invoice_created_log_entry.html"


class InvoiceDeletedLogEntry(ModelLogEntry):
    template_name = "invoice/log/invoice_deleted_log_entry.html"


class InvoiceNumberSequence(TapirModel):
    """
    The number counter of one year.

    The sequence only stores the counter. The number itself is rendered from the parameter
    ``INVOICE_NUMBER_PATTERN`` when a document is created, so changing the pattern affects only
    numbers that are assigned afterwards; numbers already stored on a document never change.
    """

    year = models.PositiveSmallIntegerField(unique=True)
    next_value = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.year}: {self.next_value}"
