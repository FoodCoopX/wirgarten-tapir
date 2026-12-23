"""Cron entry points for invoices.

Ordering matters (see the beat schedule in ``tapir/settings/deployment.py``): the payments of the
month are created at 23:59; the payment export at 05:00 creates any that are still missing, and the
joker credits are created at 04:00 before that export. The invoices are generated at 05:10, after
those tasks, and the mails go out from the configured day and time (default: 07:00 on the 1st of
the month).

On the first of a month the run also processes the previous day. A credit created after the last
regular run of the previous month - the joker credit at 04:00, an admin or pickup refund later that day -
would otherwise never get its credit note, because the next regular run belongs to the new month.

The 05:10 cron renders the PDFs of the newly created documents. The download is a lazy fallback
when a document has no file (tests, demo data, a manual creation, a failed render).
"""

import datetime
import logging

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from tapir.configuration.parameter import get_parameter_value
from tapir.invoice.services.invoice_builder import InvoiceBuilder
from tapir.invoice.services.invoice_mail_schedule import InvoiceMailSchedule
from tapir.invoice.services.invoice_mail_sender import InvoiceMailSender
from tapir.invoice.services.invoice_pdf_renderer import InvoicePdfRenderer
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_today

logger = logging.getLogger(__name__)


def _render_invoice_pdf(invoice, cache: dict) -> None:
    try:
        with transaction.atomic():
            InvoicePdfRenderer.render_invoice(invoice=invoice, cache=cache)
    except Exception:
        logger.exception("Could not render the PDF of invoice %s", invoice.id)


@shared_task
def generate_invoices_for_today(
    reference_date: datetime.date | None = None,
) -> list[str]:
    """Create the invoices of the periods covering the reference date and render their PDFs."""
    cache = {}
    if reference_date is None:
        reference_date = get_today(cache=cache)

    if not settings.INVOICE_MODULE_ENABLED or not get_parameter_value(
        key=ParameterKeys.INVOICE_ENABLED, cache=cache
    ):
        return []

    reference_dates = [reference_date]
    if reference_date.day == 1:
        reference_dates.insert(0, reference_date - datetime.timedelta(days=1))

    created_invoice_ids = []
    for date in reference_dates:
        batch_result = InvoiceBuilder.build_invoices_for_period(
            period_start=date, period_end=date, cache=cache
        )
        created_invoice_ids.extend(
            invoice.id for invoice in batch_result.created_invoices
        )
        if settings.INVOICE_RENDER_PDF_ON_CREATION:
            for invoice in batch_result.created_invoices:
                _render_invoice_pdf(invoice=invoice, cache=cache)
    return created_invoice_ids


@shared_task
def send_invoice_mails_for_today(
    reference_date: datetime.date | None = None,
    now: datetime.datetime | None = None,
) -> list[str]:
    """Mail every invoice that has not been sent yet and whose period has started.

    The cron runs every 15 minutes, so the task itself checks the configured send day and time
    (see ``InvoiceMailSchedule``). Passing ``reference_date`` and ``now`` keeps the schedule
    testable.
    """
    cache = {}
    if reference_date is None:
        reference_date = get_today(cache=cache)
    if now is None:
        now = timezone.localtime()

    if not settings.INVOICE_MODULE_ENABLED or not get_parameter_value(
        key=ParameterKeys.INVOICE_ENABLED, cache=cache
    ):
        return []

    if not InvoiceMailSchedule.is_due(
        reference_date=reference_date, now=now, cache=cache
    ):
        return []

    return InvoiceMailSender.send_unsent_invoices_until(
        reference_date=reference_date, cache=cache
    )
