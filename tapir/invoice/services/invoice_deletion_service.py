from django.db import transaction

from tapir.invoice.models import Invoice


class InvoiceDeletionService:
    """Hard deletion for the data reset: removes a document and the credit notes correcting it.

    The admin and command paths use ``InvoiceCancellationService`` instead: it enforces the delete
    rules and writes the log entry.
    """

    @classmethod
    @transaction.atomic
    def hard_delete_for_data_reset(cls, invoice: Invoice) -> None:
        invoice.credit_notes.all().delete()
        invoice.delete()
