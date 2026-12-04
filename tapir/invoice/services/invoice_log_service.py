from tapir.invoice.models import (
    Invoice,
    InvoiceCancelledLogEntry,
    InvoiceCreatedLogEntry,
    InvoiceDeletedLogEntry,
)


class InvoiceLogService:
    @classmethod
    def log_created(cls, invoice: Invoice, actor=None) -> None:
        InvoiceCreatedLogEntry().populate(
            model=invoice, user=invoice.member, actor=actor
        ).save()

    @classmethod
    def log_deleted(cls, invoice: Invoice, actor=None) -> None:
        InvoiceDeletedLogEntry().populate(
            model=invoice, user=invoice.member, actor=actor
        ).save()

    @classmethod
    def log_cancelled(cls, invoice: Invoice, actor=None) -> None:
        InvoiceCancelledLogEntry().populate(
            model=invoice, user=invoice.member, actor=actor
        ).save()
