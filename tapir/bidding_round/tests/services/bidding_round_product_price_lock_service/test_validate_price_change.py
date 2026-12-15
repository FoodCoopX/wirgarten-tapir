from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.bidding_round.config import BIDDING_ROUND_STATUS_ACTIVE
from tapir.bidding_round.services.bidding_round_product_price_lock_service import (
    BiddingRoundProductPriceLockService,
)
from tapir.bidding_round.tests.factories import BiddingRoundFactory
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    ProductFactory,
    ProductPriceFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestValidatePriceChange(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def _create_locked_product(self):
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        ProductPriceFactory.create(product=product, price=10, size=1)
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=product.type,
            status=BIDDING_ROUND_STATUS_ACTIVE,
        )
        return product, growing_period

    def test_validatePriceChange_notLocked_doesNotRaise(self):
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()

        BiddingRoundProductPriceLockService.validate_price_change(
            product=product,
            growing_period_id=growing_period.id,
            price=Decimal("99"),
            size=Decimal("99"),
        )

    def test_validatePriceChange_lockedAndUnchanged_doesNotRaise(self):
        product, growing_period = self._create_locked_product()

        BiddingRoundProductPriceLockService.validate_price_change(
            product=product,
            growing_period_id=growing_period.id,
            price=Decimal("10"),
            size=Decimal("1"),
        )

    def test_validatePriceChange_lockedAndPriceChanged_raisesValidationError(self):
        product, growing_period = self._create_locked_product()

        with self.assertRaises(ValidationError):
            BiddingRoundProductPriceLockService.validate_price_change(
                product=product,
                growing_period_id=growing_period.id,
                price=Decimal("11"),
                size=Decimal("1"),
            )

    def test_validatePriceChange_lockedAndSizeChanged_raisesValidationError(self):
        product, growing_period = self._create_locked_product()

        with self.assertRaises(ValidationError):
            BiddingRoundProductPriceLockService.validate_price_change(
                product=product,
                growing_period_id=growing_period.id,
                price=Decimal("10"),
                size=Decimal("2"),
            )

    def test_validatePriceChange_lockedWithoutProductPrice_raisesValidationError(
        self,
    ):
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=product.type,
            status=BIDDING_ROUND_STATUS_ACTIVE,
        )

        with self.assertRaises(ValidationError):
            BiddingRoundProductPriceLockService.validate_price_change(
                product=product,
                growing_period_id=growing_period.id,
                price=Decimal("10"),
                size=Decimal("1"),
            )
