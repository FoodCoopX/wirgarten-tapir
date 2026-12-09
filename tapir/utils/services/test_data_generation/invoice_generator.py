"""Demo invoices for the generated members.

The invoices come from the same builder the application uses, so numbering, purposes and tax rates
are what a real run produces; only the payments have to exist already, which is why this runs after
``rebuild_payment_history``.

**Every** growing period the data generator created is billed, the past ones included: a demo
installation should show invoices across periods, not only for the current month. A period without
payments produces no invoice, and because the builder skips periods that already have an invoice,
running this again changes nothing.

PDFs are deliberately **not** rendered: rendering is slow and ``populate`` also runs in tests. The
admin renders any invoice with "Neu erstellen"; the nightly cron does it for new ones.
"""

import datetime

from django.conf import settings
from django.utils import timezone

from tapir.invoice.config import INVOICE_STATUS_SENT
from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_builder import InvoiceBuilder
from tapir.wirgarten.models import GrowingPeriod, Member
from tapir.wirgarten.utils import get_today


class InvoiceGenerator:
    @classmethod
    def generate_invoices(cls) -> int:
        if not settings.INVOICE_MODULE_ENABLED:
            print("Invoice module disabled, skipping invoice generation")
            return 0
        if not Member.objects.filter(email__endswith="@example.com").exists():
            print("No members found, skipping invoice generation")
            return 0

        growing_periods = GrowingPeriod.objects.order_by("start_date")
        if not growing_periods.exists():
            print("No growing periods found, skipping invoice generation")
            return 0

        cache = {}
        created_count = 0
        for growing_period in growing_periods:
            batch_result = InvoiceBuilder.build_invoices_for_period(
                period_start=growing_period.start_date,
                period_end=growing_period.end_date,
                cache=cache,
            )
            created_count += len(batch_result.created_invoices)
            print(
                f"  {growing_period.start_date} - {growing_period.end_date}: "
                f"{len(batch_result.created_invoices)} invoices"
            )
            for error in batch_result.errors:
                print(f"  skipped: {error}")

        cls._mark_past_documents_as_sent(cache=cache)
        return created_count

    @classmethod
    def _mark_past_documents_as_sent(cls, cache: dict) -> int:
        """A document whose date is over has been mailed by the nightly cron."""
        documents = list(
            Invoice.objects.filter(
                invoice_date__lt=get_today(cache=cache),
                member__email__endswith="@example.com",
            )
        )
        for document in documents:
            document.status = INVOICE_STATUS_SENT
            document.sent_at = timezone.make_aware(
                datetime.datetime.combine(document.invoice_date, datetime.time(hour=7))
            )
        Invoice.objects.bulk_update(documents, ["status", "sent_at"])
        return len(documents)
