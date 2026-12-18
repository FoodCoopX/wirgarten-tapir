from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.bidding_round.config import BIDDING_ROUND_STATUS_CONFIGURATION
from tapir.bidding_round.models import BiddingRound
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.services.round_config import RoundPriceInput
from tapir.bidding_round.tests.helpers import build_end_at
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    ProductFactory,
    ProductPriceFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestCreateRound(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_createRound_default_createsConfigurationRoundWithProductType(self):
        growing_period = GrowingPeriodFactory.create()
        product_type = ProductTypeFactory.create()

        bidding_round = BiddingRoundService.create_round(
            growing_period=growing_period,
            name="Beitragsrunde Test",
            end_at=build_end_at(growing_period),
            product_type_id=product_type.id,
            target_amount_per_year=Decimal("1000.00"),
            cache={},
        )

        self.assertEqual(BIDDING_ROUND_STATUS_CONFIGURATION, bidding_round.status)
        self.assertEqual(growing_period, bidding_round.growing_period)
        self.assertEqual(product_type, bidding_round.product_type)
        self.assertEqual(Decimal("1000.00"), bidding_round.target_amount_per_year)

    def test_createRound_withoutPrices_raisesValidationError(self):
        growing_period = GrowingPeriodFactory.create()

        with self.assertRaisesMessage(
            ValidationError, "Bitte mindestens ein Produkt mit Preis konfigurieren."
        ):
            BiddingRoundService.create_round(
                growing_period=growing_period,
                name="Beitragsrunde Test",
                end_at=build_end_at(growing_period),
                product_type_id=ProductTypeFactory.create().id,
                prices=[],
                cache={},
            )

        self.assertFalse(BiddingRound.objects.exists())

    def test_createRound_withProductPrice_derivesTheReferenceValue(self):
        growing_period = GrowingPeriodFactory.create()
        product_type = ProductTypeFactory.create()
        product = ProductFactory.create(type=product_type)
        ProductPriceFactory.create(
            product=product,
            price=Decimal("120.00"),
            size=Decimal("1.5000"),
            valid_from=growing_period.start_date,
        )

        bidding_round = BiddingRoundService.create_round(
            growing_period=growing_period,
            name="Beitragsrunde Test",
            end_at=build_end_at(growing_period),
            product_type_id=product_type.id,
            prices=[
                RoundPriceInput(
                    product_id=product.id,
                    reference_value=Decimal("90.00"),
                    min_amount=Decimal("40.00"),
                    size=Decimal("1.5000"),
                )
            ],
            cache={},
        )

        self.assertEqual(
            Decimal("120.00"),
            bidding_round.prices.get(product=product).reference_value,
        )
