from decimal import Decimal

from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.bidding_round.tests.factories import (
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import ProductFactory, ProductPriceFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestFreezeReferenceValues(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_freezeReferenceValues_default_writesTheLiveValueToTheRow(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        ProductPriceFactory.create(
            product=product,
            price=Decimal("120.00"),
            size=Decimal("1.5000"),
            valid_from=bidding_round.growing_period.start_date,
        )
        price = BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("90.00"),
        )

        BiddingRoundReferenceValueService.freeze_reference_values(
            bidding_round, cache={}
        )

        price.refresh_from_db()
        self.assertEqual(Decimal("120.00"), price.reference_value)

    def test_freezeReferenceValues_withoutProductPrice_keepsTheStoredValue(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        price = BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("90.00"),
        )

        BiddingRoundReferenceValueService.freeze_reference_values(
            bidding_round, cache={}
        )

        price.refresh_from_db()
        self.assertEqual(Decimal("90.00"), price.reference_value)
