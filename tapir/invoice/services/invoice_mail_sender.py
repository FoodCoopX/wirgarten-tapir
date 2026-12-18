"""Sends the invoice mail and remembers that it went out.

The mail module renders the draft registered for ``Events.INVOICE_CREATED``; this service only
supplies the recipient and the tokens, and then marks the invoice as sent so a cron run does not
send it twice.

A cancelled document is never mailed. It stays visible so the correction can be followed, but the
member must not get a mail that presents an amount as payable after it was cancelled.

A document whose date is outside the retry window is never mailed: a backfill, a demo dataset or a
missed cron run must not notify members about invoices or credit notes that should have reached
them months ago. For a regular invoice the window follows its invoice date. A credit note carries the
start of the period it corrects as its invoice date and can be generated later in that month, so its
window follows the period end instead. A credit note that cancels an invoice is dated the day of the
cancellation while its period is the period of the cancelled invoice, which may lie months back, so
its window follows the invoice date. The rule lives in this single dispatch path, so the cron and
the admin action cannot drift apart.
"""

import datetime
import logging

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_MAIL_RETRY_WINDOW_DAYS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_mail_token_builder import InvoiceMailTokenBuilder
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.utils import get_today

logger = logging.getLogger(__name__)


class InvoiceMailSender:
    @classmethod
    def is_cancellation_credit_note(cls, invoice: Invoice) -> bool:
        return (
            invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
            and invoice.references_invoice is not None
            and invoice.references_invoice.status == INVOICE_STATUS_CANCELLED
        )

    @classmethod
    def get_mail_relevant_date(cls, invoice: Invoice) -> datetime.date:
        """The date the retry window is measured against.

        Credit notes are dated the start of the period they correct, so their window follows the
        period end; a credit note generated later in the month must still be mail-able, while a
        historical backfill stays blocked. A cancellation credit note is dated the day of the
        cancellation, so its window follows that date.
        """
        if cls.is_cancellation_credit_note(invoice=invoice):
            return invoice.invoice_date
        if invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE:
            return invoice.period_end
        return invoice.invoice_date

    @classmethod
    def is_within_retry_window(
        cls, invoice: Invoice, reference_date: datetime.date
    ) -> bool:
        window_start = reference_date - datetime.timedelta(
            days=INVOICE_MAIL_RETRY_WINDOW_DAYS
        )
        return cls.get_mail_relevant_date(invoice=invoice) >= window_start

    @classmethod
    def is_mailable(
        cls,
        invoice: Invoice,
        cache: dict,
        reference_date: datetime.date | None = None,
    ) -> bool:
        if reference_date is None:
            reference_date = get_today(cache=cache)
        if (
            invoice.status == INVOICE_STATUS_CANCELLED
            or invoice.sent_at is not None
            or invoice.status == INVOICE_STATUS_SENT
        ):
            return False
        return cls.is_within_retry_window(
            invoice=invoice, reference_date=reference_date
        )

    @classmethod
    def send_invoice_mail(
        cls,
        invoice: Invoice,
        cache: dict,
        reference_date: datetime.date | None = None,
    ) -> bool:
        """Mail a document unless it was sent, cancelled or outside the retry window."""
        if reference_date is None:
            reference_date = get_today(cache=cache)

        if invoice.status == INVOICE_STATUS_CANCELLED:
            logger.info("Not mailing %s: it was cancelled.", invoice.id)
            return False

        if invoice.sent_at is not None or invoice.status == INVOICE_STATUS_SENT:
            logger.info("Not mailing %s: it was already sent.", invoice.id)
            return False

        relevant_date = cls.get_mail_relevant_date(invoice=invoice)
        if not cls.is_within_retry_window(
            invoice=invoice, reference_date=reference_date
        ):
            logger.info(
                "Not mailing %s with relevance date %s: outside the retry window "
                "(today=%s, window=%s days).",
                invoice.id,
                relevant_date,
                reference_date,
                INVOICE_MAIL_RETRY_WINDOW_DAYS,
            )
            return False

        with transaction.atomic():
            TransactionalTrigger.fire_action(
                TransactionalTriggerData(
                    key=Events.INVOICE_CREATED,
                    recipient_id_in_base_queryset=invoice.member_id,
                    token_data=InvoiceMailTokenBuilder.build_token_data(
                        invoice=invoice
                    ),
                )
            )

            invoice.sent_at = timezone.now()
            invoice.status = INVOICE_STATUS_SENT
            invoice.save(update_fields=["sent_at", "status", "updated_at"])
        return True

    @classmethod
    def send_unsent_invoices_until(cls, reference_date, cache: dict) -> list[str]:
        """Mail every unsent document in the retry window, except cancellation credit notes.

        A cancellation credit note is only sent through the admin send action. The nightly run must
        not mail a correction on its own, so the cron query excludes it.
        """
        window_start = reference_date - datetime.timedelta(
            days=INVOICE_MAIL_RETRY_WINDOW_DAYS
        )
        invoices = (
            Invoice.objects.filter(
                sent_at__isnull=True,
                period_start__lte=reference_date,
            )
            .exclude(status=INVOICE_STATUS_CANCELLED)
            .exclude(
                document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
                references_invoice__status=INVOICE_STATUS_CANCELLED,
            )
            .filter(
                (
                    Q(invoice_date__gte=window_start)
                    & ~Q(document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE)
                )
                | (
                    Q(document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE)
                    & Q(period_end__gte=window_start)
                )
            )
            .select_related("member", "references_invoice")
        )

        sent_invoice_ids = []
        for invoice in invoices:
            if cls.send_invoice_mail(
                invoice=invoice, cache=cache, reference_date=reference_date
            ):
                sent_invoice_ids.append(invoice.id)
        return sent_invoice_ids
