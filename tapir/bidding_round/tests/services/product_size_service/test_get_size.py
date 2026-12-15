import datetime
from decimal import Decimal

from tapir.bidding_round.services.product_size_service import ProductSizeService
from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    ProductFactory,
    ProductPriceFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestGetSize(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_getSize_default_returnsTheProductPriceSize(self):
        growing_period = GrowingPeriodFactory.create()
        product = ProductFactory.create()
        ProductPriceFactory.create(
            product=product,
            size=Decimal("1.5000"),
            valid_from=growing_period.start_date - datetime.timedelta(days=1),
        )

        self.assertEqual(
            Decimal("1.5000"),
            ProductSizeService.get_size(product, growing_period, cache={}),
        )

    def test_getSize_withoutProductPrice_raisesTapirImproperlyConfigured(self):
        growing_period = GrowingPeriodFactory.create()
        product = ProductFactory.create()

        with self.assertRaises(TapirImproperlyConfigured):
            ProductSizeService.get_size(product, growing_period, cache={})
