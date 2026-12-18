"""The data of the "Rechnungen" card and its modal on the member page.

The card shows the current invoice and the next two, even when they fall into the next growing
period. The **"Alle Rechnungen"** modal lists all upcoming invoices of the current and the next
period; a toggle adds the **past** periods. An invoice that is not created yet is shown as a
preview: its positions come from the payments ``MonthPaymentBuilder`` estimates for the coming
months (those are never stored), and the renderer prints the document with a "VORSCHAU" mark.

The payments of a period are not repeated here: this card lists the invoices (and credit notes).
"""

import datetime
from decimal import Decimal

from django.db.models import Sum
from django.urls import reverse

from tapir.configuration.parameter import get_parameter_value
from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_STATUS_CREATED,
    INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
    OPTIONS_INVOICE_PURPOSE,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_builder import InvoiceBuilder, InvoicePeriod
from tapir.invoice.services.invoice_tax_service import InvoiceTaxService
from tapir.payments.services.month_payment_builder import MonthPaymentBuilder
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_first_of_next_month
from tapir.wirgarten.models import GrowingPeriod, MandateReference, Member, Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import format_date, get_today

TWO_PLACES = Decimal("0.01")
# The lookahead is bounded: a preview is only interesting for the near future, and every month
# costs a MonthPaymentBuilder run.
MAX_MONTHS_LOOKAHEAD = 24


class MemberInvoiceOverviewService:
    """Builds the rows of the card; everything here is read-only."""

    @classmethod
    def get_overview(cls, member: Member, cache: dict) -> dict:
        """``current_period``, ``next_period`` (or ``None``) and ``past_periods``, newest first."""
        today = get_today(cache=cache)
        growing_periods = TapirCache.get_all_growing_periods_ascending(cache=cache)
        current = TapirCache.get_growing_period_at_date(
            reference_date=today, cache=cache
        )
        if current is None:
            return {"current_period": None, "next_period": None, "past_periods": []}

        try:
            current_index = growing_periods.index(current)
        except ValueError:
            return {"current_period": None, "next_period": None, "past_periods": []}
        current_period = growing_periods[current_index]
        following_periods = growing_periods[current_index + 1 : current_index + 2]
        preceding_periods = list(reversed(growing_periods[:current_index]))

        estimated_payments = cls.get_estimated_payments(
            member=member,
            growing_periods=[current_period, *following_periods],
            cache=cache,
        )

        def build_block(growing_period: GrowingPeriod) -> dict:
            return {
                "title": (
                    "Vertragsperiode "
                    f"{format_date(growing_period.start_date)}"
                    f" – {format_date(growing_period.end_date)}"
                ),
                "rows": cls.build_rows(
                    member=member,
                    growing_period=growing_period,
                    estimated_payments=estimated_payments,
                    today=today,
                    cache=cache,
                ),
            }

        return {
            "current_period": build_block(current_period),
            "next_period": (
                build_block(following_periods[0]) if following_periods else None
            ),
            "past_periods": [
                build_block(growing_period) for growing_period in preceding_periods
            ],
        }

    @classmethod
    def get_current_and_next_growing_periods(cls, cache: dict) -> list[GrowingPeriod]:
        growing_periods = TapirCache.get_all_growing_periods_ascending(cache=cache)
        current = TapirCache.get_growing_period_at_date(
            reference_date=get_today(cache=cache), cache=cache
        )
        if current is None:
            return []
        try:
            current_index = growing_periods.index(current)
        except ValueError:
            return []
        return growing_periods[current_index : current_index + 2]

    @classmethod
    def build_rows(
        cls,
        member: Member,
        growing_period: GrowingPeriod,
        estimated_payments: list[Payment],
        today: datetime.date,
        cache: dict,
    ) -> list[dict]:
        """The existing invoices of the period, followed by the previews of the missing ones.

        A period that is over produces no invoice preview: a missing invoice there is a gap in the
        data (the admin can create it), not an invoice that is still to come. A credit note is the
        exception: the member should see a credit that has no document yet as a preview, even for a
        month that is already over.
        """
        rows = cls.build_rows_of_existing_invoices(
            member=member, growing_period=growing_period
        )
        handled = {(row["purpose"], row["period_start"]) for row in rows}

        for purpose, period in cls._iter_preview_periods(
            member=member, growing_period=growing_period, cache=cache
        ):
            if (purpose, period.start) in handled:
                continue
            if cls._is_preview_outdated(period=period, purpose=purpose, today=today):
                continue
            row = cls._build_preview_row(
                member=member,
                purpose=purpose,
                period=period,
                estimated_payments=estimated_payments,
                cache=cache,
            )
            if row is None:
                continue
            handled.add((purpose, period.start))
            rows.append(row)

        return sorted(rows, key=lambda row: (row["period_start"], row["purpose"]))

    @classmethod
    def _iter_preview_periods(
        cls, member: Member, growing_period: GrowingPeriod, cache: dict
    ):
        for purpose in InvoiceBuilder.get_purposes(
            member=member,
            period_start=growing_period.start_date,
            cache=cache,
        ):
            for reference_date in cls.iterate_first_of_months(growing_period):
                period = InvoiceBuilder.get_invoice_period(
                    member=member,
                    purpose=purpose,
                    reference_date=reference_date,
                    cache=cache,
                )
                if not (
                    growing_period.start_date <= period.start <= growing_period.end_date
                ):
                    continue
                yield purpose, period

    @staticmethod
    def _is_preview_outdated(
        period: InvoicePeriod, purpose: str, today: datetime.date
    ) -> bool:
        # A credit note is shown as a preview even in a period that is over: the credit exists,
        # but its document (which needs the invoice of the same period) may not have been created
        # yet.
        return period.end < today and purpose != INVOICE_PURPOSE_CREDITS

    @classmethod
    def _build_preview_row(
        cls,
        member: Member,
        purpose: str,
        period: InvoicePeriod,
        estimated_payments: list[Payment],
        cache: dict,
    ) -> dict | None:
        items = InvoiceBuilder.build_preview_items(
            member=member,
            purpose=purpose,
            period=period,
            cache=cache,
            payments=estimated_payments,
        )
        if not items:
            return None
        return cls.build_row(
            member=member,
            purpose=purpose,
            period_start=period.start,
            period_end=period.end,
            total_gross=cls.get_total_gross(items=items),
            is_preview=True,
        )

    @classmethod
    def build_rows_of_existing_invoices(
        cls, member: Member, growing_period: GrowingPeriod
    ) -> list[dict]:
        invoices = (
            Invoice.objects.filter(
                member=member,
                period_start__range=(
                    growing_period.start_date,
                    growing_period.end_date,
                ),
            )
            .annotate(total_gross=Sum("items__amount_gross"))
            .order_by("period_start", "purpose")
        )
        return [
            {
                "is_preview": False,
                "number": invoice.number,
                "status": invoice.status,
                "purpose": invoice.purpose,
                "purpose_label": invoice.get_purpose_display(),
                "invoice_date": invoice.invoice_date,
                "period_start": invoice.period_start,
                "period_end": invoice.period_end,
                "total_gross": invoice.total_gross or Decimal(0),
                "url": reverse("invoice:invoice_preview", args=[invoice.id]),
            }
            for invoice in invoices
        ]

    @classmethod
    def build_row(
        cls,
        member: Member,
        purpose: str,
        period_start: datetime.date,
        period_end: datetime.date,
        total_gross: Decimal,
        is_preview: bool,
    ) -> dict:
        label_map = dict(OPTIONS_INVOICE_PURPOSE)
        return {
            "is_preview": is_preview,
            "number": None,
            "status": INVOICE_STATUS_CREATED,
            "purpose": purpose,
            "purpose_label": label_map.get(purpose, purpose),
            "invoice_date": period_start,
            "period_start": period_start,
            "period_end": period_end,
            "total_gross": total_gross,
            "url": reverse(
                "invoice:invoice_potential_preview",
                args=[member.id, purpose, period_start.isoformat()],
            ),
        }

    @classmethod
    def get_total_gross(cls, items: list[InvoiceItem]) -> Decimal:
        return sum((item.amount_gross for item in items), Decimal(0)).quantize(
            TWO_PLACES
        )

    @classmethod
    def iterate_first_of_months(cls, growing_period: GrowingPeriod):
        first_of_month = growing_period.start_date.replace(day=1)
        while first_of_month <= growing_period.end_date:
            yield first_of_month
            first_of_month = get_first_of_next_month(first_of_month)

    @classmethod
    def get_estimated_payments(
        cls, member: Member, growing_periods: list[GrowingPeriod], cache: dict
    ) -> list[Payment]:
        """The payments the builder estimates for the coming months; they are not stored.

        Same mechanism as the future payments of the member page (``GetFutureMemberPaymentsApiView``):
        ``MonthPaymentBuilder`` computes the payments of a month in memory, so an invoice of a month
        that has not started yet can be previewed.
        """
        if not growing_periods:
            return []
        mandate_ref_ids = set(
            MandateReference.objects.filter(member=member).values_list("ref", flat=True)
        )
        last_month = growing_periods[-1].end_date.replace(day=1)
        first_of_month = get_today(cache=cache).replace(day=1)
        generated_payments: set[Payment] = set()
        estimated_payments: set[Payment] = set()
        for _ in range(MAX_MONTHS_LOOKAHEAD):
            if first_of_month > last_month:
                break
            payments = MonthPaymentBuilder.build_payments_for_month(
                reference_date=first_of_month,
                cache=cache,
                generated_payments=generated_payments,
            )
            estimated_payments.update(
                payment
                for payment in payments
                if payment.mandate_ref_id in mandate_ref_ids
            )
            generated_payments.update(estimated_payments)
            first_of_month = get_first_of_next_month(first_of_month)
        return list(estimated_payments)

    @classmethod
    def build_preview_invoice(
        cls,
        member: Member,
        purpose: str,
        period_start: datetime.date,
        cache: dict,
    ) -> tuple[Invoice | None, list[InvoiceItem]]:
        """The invoice an invoice of that period would be, without storing anything.

        ``(None, [])`` when there is nothing to preview: unknown purpose, no growing period, the
        invoice exists by now, or the period has no billable positions.
        """
        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=period_start, cache=cache
        )
        if growing_period is None:
            return None, []
        if Invoice.objects.filter(
            member=member, purpose=purpose, period_start=period_start
        ).exists():
            return None, []
        period = InvoiceBuilder.get_invoice_period(
            member=member, purpose=purpose, reference_date=period_start, cache=cache
        )
        if period.start != period_start:
            return None, []
        items = InvoiceBuilder.build_preview_items(
            member=member,
            purpose=purpose,
            period=period,
            cache=cache,
            payments=cls.get_estimated_payments(
                member=member,
                growing_periods=cls.get_current_and_next_growing_periods(cache=cache),
                cache=cache,
            ),
        )
        if not items:
            return None, []

        payment_term_days = get_parameter_value(
            key=ParameterKeys.INVOICE_PAYMENT_TERM_DAYS, cache=cache
        )
        is_credit_note = purpose == INVOICE_PURPOSE_CREDITS
        tax_note = (
            InvoiceTaxService.get_tax_note(cache=cache)
            if any(
                item.effective_tax_category != INVOICE_TAX_CATEGORY_OUT_OF_SCOPE
                for item in items
            )
            else ""
        )
        return (
            Invoice(
                member=member,
                growing_period=growing_period,
                purpose=purpose,
                document_type=(
                    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
                    if is_credit_note
                    else Invoice._meta.get_field("document_type").default
                ),
                references_invoice=(
                    InvoiceBuilder._get_invoice_to_correct(
                        member=member,
                        period=period,
                    )
                    if is_credit_note
                    else None
                ),
                period_start=period.start,
                period_end=period.end,
                invoice_date=InvoiceBuilder.get_invoice_date(
                    period=period, cache=cache
                ),
                due_date=InvoiceBuilder.get_invoice_date(period=period, cache=cache)
                + datetime.timedelta(days=payment_term_days),
                tax_regime=InvoiceTaxService.get_tax_regime(cache=cache),
                tax_note=tax_note,
            ),
            items,
        )
