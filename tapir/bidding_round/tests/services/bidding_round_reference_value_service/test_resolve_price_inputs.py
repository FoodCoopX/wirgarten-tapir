from decimal import Decimal

from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.bidding_round.services.round_config import RoundPriceInput
from tapir.bidding_round.tests.factories import (
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    ProductFactory,
    ProductPriceFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestResolvePriceInputs(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_resolvePriceInputs_default_usesTheProductPriceAndKeepsTheFallback(self):
        growing_period = GrowingPeriodFactory.create()
        product_with_price = ProductFactory.create()
        product_without_price = ProductFactory.create()
        ProductPriceFactory.create(
            product=product_with_price,
            price=Decimal("120.00"),
            size=Decimal("1.5000"),
            valid_from=growing_period.start_date,
        )
        prices = [
            RoundPriceInput(
                product_id=product_with_price.id,
                reference_value=Decimal("90.00"),
                min_amount=Decimal("40.00"),
                size=Decimal("1.5000"),
            ),
            RoundPriceInput(
                product_id=product_without_price.id,
                reference_value=Decimal("70.00"),
                min_amount=Decimal("30.00"),
                size=Decimal("1.0000"),
            ),
        ]

        resolved = BiddingRoundReferenceValueService.resolve_price_inputs(
            prices, growing_period, cache={}
        )

        self.assertEqual(Decimal("120.00"), resolved[0].reference_value)
        self.assertEqual(Decimal("70.00"), resolved[1].reference_value)

    def test_resolvePriceInputs_withRoundWithoutProductPrice_usesTheStoredValue(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("60.00"),
        )
        price = RoundPriceInput(
            product_id=product.id,
            reference_value=None,
            min_amount=None,
            size=Decimal("1.0000"),
        )

        resolved = BiddingRoundReferenceValueService.resolve_price_inputs(
            [price],
            bidding_round.growing_period,
            cache={},
            bidding_round=bidding_round,
        )

        self.assertEqual(Decimal("60.00"), resolved[0].reference_value)
