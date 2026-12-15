from tapir.bidding_round.config import (
    BIDDING_ROUND_STATUS_ACTIVE,
    BIDDING_ROUND_STATUS_CLOSED,
    BIDDING_ROUND_STATUS_CONFIGURATION,
)
from tapir.bidding_round.services.bidding_round_product_price_lock_service import (
    BiddingRoundProductPriceLockService,
)
from tapir.bidding_round.tests.factories import BiddingRoundFactory
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    ProductFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestIsLocked(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_isLocked_activeRoundForProductType_returnsTrue(self):
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=product.type,
            status=BIDDING_ROUND_STATUS_ACTIVE,
        )

        self.assertTrue(
            BiddingRoundProductPriceLockService.is_locked(product, growing_period.id)
        )

    def test_isLocked_noGrowingPeriod_returnsFalse(self):
        product = ProductFactory.create()
        BiddingRoundFactory.create(
            product_type=product.type,
            status=BIDDING_ROUND_STATUS_ACTIVE,
        )

        self.assertFalse(BiddingRoundProductPriceLockService.is_locked(product, None))

    def test_isLocked_activeRoundForOtherProductType_returnsFalse(self):
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=ProductTypeFactory.create(),
            status=BIDDING_ROUND_STATUS_ACTIVE,
        )

        self.assertFalse(
            BiddingRoundProductPriceLockService.is_locked(product, growing_period.id)
        )

    def test_isLocked_roundInConfigurationStatus_returnsFalse(self):
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=product.type,
            status=BIDDING_ROUND_STATUS_CONFIGURATION,
        )

        self.assertFalse(
            BiddingRoundProductPriceLockService.is_locked(product, growing_period.id)
        )

    def test_isLocked_roundInClosedStatus_returnsFalse(self):
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=product.type,
            status=BIDDING_ROUND_STATUS_CLOSED,
        )

        self.assertFalse(
            BiddingRoundProductPriceLockService.is_locked(product, growing_period.id)
        )
