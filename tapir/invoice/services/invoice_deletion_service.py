from django.db import transaction

from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_log_service import InvoiceLogService


class InvoiceDeletionService:
    """Deletes a document and the credit notes that correct it."""

    @classmethod
    @transaction.atomic
    def delete_invoice(cls, invoice: Invoice, actor=None) -> None:
        credit_notes = list(invoice.credit_notes.all())
        for document in [invoice, *credit_notes]:
            InvoiceLogService.log_deleted(invoice=document, actor=actor)
        invoice.credit_notes.all().delete()
        invoice.delete()
