import datetime
from decimal import Decimal

from apps.commissioning.models import ShareTypeVariation

from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
)
from tapir.wirgarten.constants import WEEKLY, EVEN_WEEKS
from tapir.wirgarten.models import Product, TaxRate
from tapir.wirgarten.tests.factories import (
    ProductFactory,
    ProductPriceFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestBuildPriceWindows(TapirIntegrationTest):
    def test_buildPriceWindows_priceAndTaxRateChanges_returnsOneWindowPerWeekWithAChange(
        self,
    ):
        product = self._create_product(delivery_cycle=WEEKLY[0])
        ProductPriceFactory.create(
            product=product, price=52, valid_from=datetime.date(2029, 3, 1)
        )
        ProductPriceFactory.create(
            product=product, price=104, valid_from=datetime.date(2030, 3, 1)
        )
        TaxRate.objects.create(
            product_type=product.type,
            tax_rate=0.07,
            valid_from=datetime.date(2029, 1, 1),
        )
        TaxRate.objects.create(
            product_type=product.type,
            tax_rate=0.19,
            valid_from=datetime.date(2030, 6, 3),
        )

        windows = JasminSynchronisationService.build_price_windows(
            tapir_product=product,
            jasmin_product=ShareTypeVariation(valid_from=datetime.date(2030, 1, 7)),
            cache={},
        )

        self.assertEqual(
            [
                {
                    "valid_from": datetime.date(2030, 1, 7),
                    "valid_until": datetime.date(2030, 2, 24),
                    "price_per_delivery": Decimal("12.00"),
                    "tax_rate": Decimal("7.00"),
                },
                {
                    "valid_from": datetime.date(2030, 2, 25),
                    "valid_until": datetime.date(2030, 6, 2),
                    "price_per_delivery": Decimal("24.00"),
                    "tax_rate": Decimal("7.00"),
                },
                {
                    "valid_from": datetime.date(2030, 6, 3),
                    "valid_until": None,
                    "price_per_delivery": Decimal("24.00"),
                    "tax_rate": Decimal("19.00"),
                },
            ],
            windows,
        )

    def test_buildPriceWindows_unchangedValuesAndChangesAfterTheEnd_returnsOnlyWindowsWithinTheValidity(
        self,
    ):
        product = self._create_product(delivery_cycle=EVEN_WEEKS[0])
        ProductPriceFactory.create(
            product=product, price=52, valid_from=datetime.date(2030, 1, 1)
        )
        ProductPriceFactory.create(
            product=product, price=104, valid_from=datetime.date(2030, 9, 2)
        )
        for valid_from in [datetime.date(2030, 1, 1), datetime.date(2030, 3, 4)]:
            TaxRate.objects.create(
                product_type=product.type, tax_rate=0.07, valid_from=valid_from
            )

        windows = JasminSynchronisationService.build_price_windows(
            tapir_product=product,
            jasmin_product=ShareTypeVariation(
                valid_from=datetime.date(2030, 1, 7),
                valid_until=datetime.date(2030, 6, 30),
            ),
            cache={},
        )

        self.assertEqual(
            [
                {
                    "valid_from": datetime.date(2030, 1, 7),
                    "valid_until": None,
                    "price_per_delivery": Decimal("24.00"),
                    "tax_rate": Decimal("7.00"),
                },
            ],
            windows,
        )

    def test_buildPriceWindows_productWithoutPrice_returnsNoWindow(self):
        product = self._create_product(delivery_cycle=WEEKLY[0])

        windows = JasminSynchronisationService.build_price_windows(
            tapir_product=product,
            jasmin_product=ShareTypeVariation(valid_from=datetime.date(2030, 1, 7)),
            cache={},
        )

        self.assertEqual([], windows)

    @staticmethod
    def _create_product(delivery_cycle: str) -> Product:
        return ProductFactory.create(
            type=ProductTypeFactory.create(delivery_cycle=delivery_cycle)
        )
