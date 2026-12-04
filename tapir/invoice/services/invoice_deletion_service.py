from django.db import transaction

from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_log_service import InvoiceLogService


class InvoiceDeletionService:
    """Deletes a document and the credit notes that correct it.

    ``delete_invoice`` is the admin and command path and writes one log entry per document.
    ``hard_delete_for_data_reset`` skips the log because the reset removes the history as well.
    """

    @classmethod
    @transaction.atomic
    def delete_invoice(cls, invoice: Invoice, actor=None) -> None:
        credit_notes = list(invoice.credit_notes.all())
        for document in [invoice, *credit_notes]:
            InvoiceLogService.log_deleted(invoice=document, actor=actor)
        cls._delete_documents(invoice=invoice)

    @classmethod
    @transaction.atomic
    def hard_delete_for_data_reset(cls, invoice: Invoice) -> None:
        cls._delete_documents(invoice=invoice)

    @classmethod
    def _delete_documents(cls, invoice: Invoice) -> None:
        invoice.credit_notes.all().delete()
        invoice.delete()
