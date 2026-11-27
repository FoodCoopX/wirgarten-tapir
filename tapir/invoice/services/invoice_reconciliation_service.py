"""The reconciliation table: invoices, credit notes, debits and payouts per member.

The invoice is a snapshot of the payments. A direct debit carries the full amount that was
invoiced; a credit gets a credit note of its own (the GU document, stored as an invoice with
``document_type=credit_note``) and is paid out as a separate negative payment of type
``Auszahlung``. So for every member the same period has to satisfy::

    sum(invoice items, gross) + sum(credit note items, gross) == debits - payouts

The credit note positions are stored negative, and the payout column shows the absolute payout
amount, so the left side is the amount that was debited net of the refunds and the right side is
what the payments say was debited. A difference means one of:

* a payment changed after the invoice was created (``rebuild_payment_history``), the invoice keeps
  the snapshot,
* a document is missing.

Two known, intentional cases also show as a difference, so the table is a list of candidates, not a
defect list: a credit in a period that has no normal invoice yet gets its payout but no credit note
until that period is billed, and a credit without a payout is already settled. ``credits_total``
still shows such credits as information.

``credits_total`` is informational: the sum of the member credits of the period, whether a payout
was created or not. It shows where credits exist that the invoice side does not explain.
"""

from decimal import Decimal

from django.db.models import Q, Sum

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_STATUS_CANCELLED,
)
from tapir.invoice.models import Invoice
from tapir.payments.config import PAYMENT_TYPE_CREDIT_PAYOUT
from tapir.payments.models import MemberCredit
from tapir.wirgarten.models import GrowingPeriod, Member, Payment

TWO_PLACES = Decimal("0.01")
# A difference this small is rounding, not a mismatch.
TOLERANCE = Decimal("0.01")


class InvoiceReconciliationService:
    """Builds the rows of the reconciliation table; everything here is read-only."""

    @classmethod
    def build_rows(
        cls,
        cache: dict,
        growing_period: GrowingPeriod | None = None,
        only_mismatches: bool = False,
    ) -> list[dict]:
        """One row per member that has an invoice, a credit or a payment in the period.

        ``growing_period=None`` looks at all periods. Mismatches come first, the largest difference
        first, so the likely errors are at the top of the table. The result is memoised in the
        request cache, so a second call in the same request does not repeat the four aggregates.
        """
        cache_key = (
            "invoice_reconciliation",
            growing_period.id if growing_period is not None else None,
            only_mismatches,
        )
        if cache_key in cache:
            return cache[cache_key]

        invoice_totals = cls._get_invoice_totals(growing_period=growing_period)
        debit_totals, payout_totals = cls._get_payment_totals(
            growing_period=growing_period
        )
        credit_totals = cls._get_credit_totals(growing_period=growing_period)

        member_ids = (
            set(invoice_totals)
            | set(debit_totals)
            | set(payout_totals)
            | set(credit_totals)
        )
        members = Member.objects.filter(id__in=member_ids)

        rows = []
        for member in members:
            totals = invoice_totals.get(member.id, {})
            invoices_total = totals.get(INVOICE_DOCUMENT_TYPE_INVOICE, Decimal(0))
            credit_notes_total = totals.get(
                INVOICE_DOCUMENT_TYPE_CREDIT_NOTE, Decimal(0)
            )
            debits_total = debit_totals.get(member.id, Decimal(0))
            payouts_total = payout_totals.get(member.id, Decimal(0))
            credits_total = credit_totals.get(member.id, Decimal(0))
            difference = (
                invoices_total + credit_notes_total - debits_total + payouts_total
            ).quantize(TWO_PLACES)
            is_mismatch = abs(difference) > TOLERANCE
            if only_mismatches and not is_mismatch:
                continue
            rows.append(
                {
                    "member": member,
                    "invoices_total": invoices_total,
                    "credit_notes_total": credit_notes_total,
                    "debits_total": debits_total,
                    "payouts_total": payouts_total,
                    "credits_total": credits_total,
                    "difference": difference,
                    "is_mismatch": is_mismatch,
                }
            )

        rows.sort(
            key=lambda row: (
                not row["is_mismatch"],
                -abs(row["difference"]),
                row["member"].last_name or "",
                row["member"].first_name or "",
            )
        )
        cache[cache_key] = rows
        return rows

    @classmethod
    def _get_invoice_totals(cls, growing_period: GrowingPeriod | None) -> dict:
        """``{member_id: {document_type: gross total}}`` for the non-void documents.

        A cancelled invoice is void, and a credit note correcting a cancelled invoice is void with
        it. Both stay visible in the lists, but they must not count in the reconciliation sum.
        """
        invoices = Invoice.objects.exclude(
            Q(status=INVOICE_STATUS_CANCELLED)
            | Q(
                document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
                references_invoice__status=INVOICE_STATUS_CANCELLED,
            )
        )
        if growing_period is not None:
            invoices = invoices.filter(
                period_start__range=(
                    growing_period.start_date,
                    growing_period.end_date,
                )
            )
        totals: dict[str, dict[str, Decimal]] = {}
        for row in invoices.values("member_id", "document_type").annotate(
            total=Sum("items__amount_gross")
        ):
            member_totals = totals.setdefault(
                row["member_id"],
                {
                    INVOICE_DOCUMENT_TYPE_INVOICE: Decimal(0),
                    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE: Decimal(0),
                },
            )
            member_totals[row["document_type"]] = row["total"] or Decimal(0)
        return totals

    @classmethod
    def _get_payment_totals(
        cls, growing_period: GrowingPeriod | None
    ) -> tuple[dict, dict]:
        """``{member_id: total}`` for the direct debits and the credit payouts of the period.

        The two are kept apart: a debit is money the member owes, a payout is a refund. The payout
        total is positive, matching the "Auszahlungen" column and the subtraction in the equation.
        """
        payments = Payment.objects.all()
        if growing_period is not None:
            payments = payments.filter(
                due_date__range=(growing_period.start_date, growing_period.end_date)
            )

        debit_totals: dict[str, Decimal] = {}
        payout_totals: dict[str, Decimal] = {}
        for row in payments.values("mandate_ref__member_id", "type").annotate(
            total=Sum("amount")
        ):
            member_id = row["mandate_ref__member_id"]
            total = row["total"] or Decimal(0)
            if row["type"] == PAYMENT_TYPE_CREDIT_PAYOUT:
                payout_totals[member_id] = payout_totals.get(
                    member_id, Decimal(0)
                ) + abs(total)
            else:
                debit_totals[member_id] = (
                    debit_totals.get(member_id, Decimal(0)) + total
                )
        return debit_totals, payout_totals

    @classmethod
    def _get_credit_totals(cls, growing_period: GrowingPeriod | None) -> dict:
        """``{member_id: total amount}`` for the member credits of the period."""
        member_credits = MemberCredit.objects.all()
        if growing_period is not None:
            member_credits = member_credits.filter(
                due_date__range=(growing_period.start_date, growing_period.end_date)
            )
        return {
            row["member_id"]: row["total"] or Decimal(0)
            for row in member_credits.values("member_id").annotate(total=Sum("amount"))
        }
