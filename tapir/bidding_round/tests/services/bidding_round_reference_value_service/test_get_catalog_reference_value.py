from decimal import Decimal

from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    ProductFactory,
    ProductPriceFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestGetCatalogReferenceValue(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_getCatalogReferenceValue_default_takesTheProductPriceAsIs(self):
        growing_period = GrowingPeriodFactory.create()
        product = ProductFactory.create()
        ProductPriceFactory.create(
            product=product,
            price=Decimal("120.00"),
            size=Decimal("1.5000"),
            valid_from=growing_period.start_date,
        )

        self.assertEqual(
            Decimal("120.00"),
            BiddingRoundReferenceValueService.get_catalog_reference_value(
                product, growing_period, cache={}
            ),
        )

    def test_getCatalogReferenceValue_withoutProductPrice_returnsNone(self):
        growing_period = GrowingPeriodFactory.create()
        product = ProductFactory.create()

        self.assertIsNone(
            BiddingRoundReferenceValueService.get_catalog_reference_value(
                product, growing_period, cache={}
            )
        )

    def test_getCatalogReferenceValue_sizeZero_doesNotDivideThePrice(self):
        growing_period = GrowingPeriodFactory.create()
        product = ProductFactory.create()
        ProductPriceFactory.create(
            product=product,
            price=Decimal("120.00"),
            size=Decimal("0"),
            valid_from=growing_period.start_date,
        )

        self.assertEqual(
            Decimal("120.00"),
            BiddingRoundReferenceValueService.get_catalog_reference_value(
                product, growing_period, cache={}
            ),
        )
