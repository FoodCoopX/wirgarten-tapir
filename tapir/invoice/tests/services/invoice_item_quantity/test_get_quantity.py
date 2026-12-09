from decimal import Decimal

from django.test import SimpleTestCase

from tapir.invoice.config import (
    INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP,
    INVOICE_ITEM_KIND_COOP_SHARES,
    INVOICE_ITEM_KIND_DELIVERY_CHARGE,
    INVOICE_ITEM_KIND_PRODUCT,
    INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION,
)
from tapir.invoice.services.invoice_item_quantity import InvoiceItemQuantityService
from tapir.invoice.tests.services.invoice_item_quantity.helpers import (
    create_payment,
    day,
)


class TestGetQuantity(SimpleTestCase):
    def test_getQuantity_productHalfYear_isTheNumberOfMonths(self):
        payment = create_payment(range_start=day(1), range_end=day(6, 30))

        self.assertEqual(
            Decimal("6.00"),
            InvoiceItemQuantityService.get_quantity(
                payment=payment, kind=INVOICE_ITEM_KIND_PRODUCT
            ),
        )

    def test_getQuantity_solidarityHalfYear_isTheNumberOfMonths(self):
        payment = create_payment(range_start=day(1), range_end=day(6, 30))

        self.assertEqual(
            Decimal("6.00"),
            InvoiceItemQuantityService.get_quantity(
                payment=payment, kind=INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION
            ),
        )

    def test_getQuantity_oneOffKinds_areOne(self):
        payment = create_payment(range_start=day(1), range_end=day(6, 30))

        for kind in [
            INVOICE_ITEM_KIND_DELIVERY_CHARGE,
            INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP,
            INVOICE_ITEM_KIND_COOP_SHARES,
        ]:
            with self.subTest(kind=kind):
                self.assertEqual(
                    Decimal("1.00"),
                    InvoiceItemQuantityService.get_quantity(payment=payment, kind=kind),
                )

    def test_getQuantity_productWithoutRange_isOne(self):
        payment = create_payment(range_start=None, range_end=None)

        self.assertEqual(
            Decimal("1.00"),
            InvoiceItemQuantityService.get_quantity(
                payment=payment, kind=INVOICE_ITEM_KIND_PRODUCT
            ),
        )
