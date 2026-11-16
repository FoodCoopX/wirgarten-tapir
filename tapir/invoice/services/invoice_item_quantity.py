"""The quantity of an invoice position and the unit price derived from it.

A position is one payment. A recurring position bills months: the months the payment range covers,
a partially covered month counting by its days. One-off positions (coop shares, membership fee,
delivery charge, credits) keep the quantity 1. The unit price is derived from the amount, never the
other way around: the amount is the debited payment and must not change, so the rounded unit price
can differ from ``amount_net / quantity`` by a few cents.
"""

import datetime
from decimal import ROUND_HALF_UP, Decimal

from dateutil.relativedelta import relativedelta

from tapir.invoice.config import (
    INVOICE_ITEM_KIND_PRODUCT,
    INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION,
)
from tapir.utils.services.date_range_overlap_checker import DateRangeOverlapChecker
from tapir.utils.shortcuts import get_first_of_next_month, get_last_day_of_month
from tapir.wirgarten.models import Payment

ONE = Decimal("1.00")
TWO_PLACES = Decimal("0.01")


class InvoiceItemQuantityService:
    # The item kinds whose quantity is a number of months. The ZUGFeRD builder uses the same set to
    # choose the unit code (MON for these, C62 for everything else), so the two cannot drift apart.
    MONTH_BASED_ITEM_KINDS = {
        INVOICE_ITEM_KIND_PRODUCT,
        INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION,
    }

    @classmethod
    def get_quantity_for_range(
        cls,
        range_start: datetime.date | None,
        range_end: datetime.date | None,
        kind: str,
    ) -> Decimal:
        """The months a recurring range bills; 1 for every one-off position."""
        if kind not in cls.MONTH_BASED_ITEM_KINDS:
            return ONE
        if range_start is None or range_end is None:
            return ONE
        return cls.get_number_of_months(
            range_start=range_start, range_end=range_end
        ).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    @classmethod
    def get_quantity(cls, payment: Payment, kind: str) -> Decimal:
        """The months a recurring payment bills; 1 for every one-off position."""
        return cls.get_quantity_for_range(
            range_start=payment.subscription_payment_range_start,
            range_end=payment.subscription_payment_range_end,
            kind=kind,
        )

    @classmethod
    def get_unit_price_net(cls, amount_net: Decimal, quantity: Decimal) -> Decimal:
        """The net unit price of an amount spread over a quantity."""
        if not quantity:
            return amount_net
        return (amount_net / quantity).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    @classmethod
    def get_number_of_months(
        cls, range_start: datetime.date, range_end: datetime.date
    ) -> Decimal:
        """The calendar months a range covers; a partially covered month counts by its days."""
        if range_end < range_start:
            return Decimal(0)

        total = Decimal(0)
        first_of_month = range_start.replace(day=1)
        while first_of_month <= range_end:
            days_in_month = (
                get_first_of_next_month(first_of_month) - first_of_month
            ).days
            days_of_overlap = DateRangeOverlapChecker.get_number_of_days_of_overlap(
                range_1_start=first_of_month,
                range_1_end=get_last_day_of_month(first_of_month),
                range_2_start=range_start,
                range_2_end=range_end,
            )
            total += Decimal(days_of_overlap) / Decimal(days_in_month)
            first_of_month += relativedelta(months=1)
        return total
