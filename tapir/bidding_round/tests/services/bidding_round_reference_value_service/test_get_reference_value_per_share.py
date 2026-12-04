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


class TestGetReferenceValuePerShare(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_getReferenceValuePerShare_default_dividesPriceBySize(self):
        growing_period = GrowingPeriodFactory.create()
        product = ProductFactory.create()
        ProductPriceFactory.create(
            product=product,
            price=Decimal("120.00"),
            size=Decimal("1.5000"),
            valid_from=growing_period.start_date,
        )

        self.assertEqual(
            Decimal("80.00"),
            BiddingRoundReferenceValueService.get_reference_value_per_share(
                product, growing_period, cache={}
            ),
        )

    def test_getReferenceValuePerShare_withoutProductPrice_returnsNone(self):
        growing_period = GrowingPeriodFactory.create()
        product = ProductFactory.create()

        self.assertIsNone(
            BiddingRoundReferenceValueService.get_reference_value_per_share(
                product, growing_period, cache={}
            )
        )

    def test_getReferenceValuePerShare_sizeZero_returnsNone(self):
        growing_period = GrowingPeriodFactory.create()
        product = ProductFactory.create()
        ProductPriceFactory.create(
            product=product,
            price=Decimal("120.00"),
            size=Decimal("0"),
            valid_from=growing_period.start_date,
        )

        self.assertIsNone(
            BiddingRoundReferenceValueService.get_reference_value_per_share(
                product, growing_period, cache={}
            )
        )
