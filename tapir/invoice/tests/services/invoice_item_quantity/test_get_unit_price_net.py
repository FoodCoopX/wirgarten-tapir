from decimal import Decimal

from django.test import SimpleTestCase

from tapir.invoice.services.invoice_item_quantity import get_unit_price_net


class TestGetUnitPriceNet(SimpleTestCase):
    def test_getUnitPriceNet_dividesAndRoundsToTwoPlaces(self):
        self.assertEqual(
            Decimal("33.33"), get_unit_price_net(Decimal("200.00"), Decimal("6.00"))
        )
        self.assertEqual(
            Decimal("16.67"), get_unit_price_net(Decimal("100.00"), Decimal("6.00"))
        )

    def test_getUnitPriceNet_zeroQuantity_returnsTheAmount(self):
        self.assertEqual(
            Decimal("100.00"), get_unit_price_net(Decimal("100.00"), Decimal(0))
        )
