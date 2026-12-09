import datetime
from decimal import Decimal

from django.test import SimpleTestCase

from tapir.invoice.services.invoice_item_quantity import InvoiceItemQuantityService
from tapir.invoice.tests.services.invoice_item_quantity.helpers import day


class TestGetNumberOfMonths(SimpleTestCase):
    def test_getNumberOfMonths_fullHalfYear_returnsSix(self):
        self.assertEqual(
            Decimal(6),
            InvoiceItemQuantityService.get_number_of_months(
                range_start=day(1), range_end=day(6, 30)
            ),
        )

    def test_getNumberOfMonths_oneMonth_returnsOne(self):
        self.assertEqual(
            Decimal(1),
            InvoiceItemQuantityService.get_number_of_months(
                range_start=day(1), range_end=day(1, 31)
            ),
        )

    def test_getNumberOfMonths_partialMonth_countsTheDays(self):
        self.assertEqual(
            Decimal("4.5"),
            InvoiceItemQuantityService.get_number_of_months(
                range_start=day(2, 15), range_end=day(6, 30)
            ),
        )

    def test_getNumberOfMonths_leapYearFebruary_countsTheTwentyNineDays(self):
        self.assertEqual(
            Decimal(1),
            InvoiceItemQuantityService.get_number_of_months(
                range_start=datetime.date(year=2024, month=2, day=1),
                range_end=datetime.date(year=2024, month=2, day=29),
            ),
        )

    def test_getNumberOfMonths_endBeforeStart_returnsZero(self):
        self.assertEqual(
            Decimal(0),
            InvoiceItemQuantityService.get_number_of_months(
                range_start=day(6), range_end=day(1)
            ),
        )
