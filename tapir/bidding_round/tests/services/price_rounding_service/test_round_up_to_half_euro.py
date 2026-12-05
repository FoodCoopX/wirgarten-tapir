from decimal import Decimal

from tapir.bidding_round.services.price_rounding_service import (
    PriceRoundingService,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestRoundUpToHalfEuro(TapirIntegrationTest):
    def test_roundUpToHalfEuro_default_roundsPositiveValuesUp(self):
        self.assertEqual(
            Decimal("0.50"),
            PriceRoundingService.round_up_to_half_euro(Decimal("0.01")),
        )
        self.assertEqual(
            Decimal("0.50"),
            PriceRoundingService.round_up_to_half_euro(Decimal("0.50")),
        )
        self.assertEqual(
            Decimal("1.00"),
            PriceRoundingService.round_up_to_half_euro(Decimal("0.51")),
        )
        self.assertEqual(
            Decimal("77.00"),
            PriceRoundingService.round_up_to_half_euro(Decimal("77.00")),
        )
        self.assertEqual(
            Decimal("77.50"),
            PriceRoundingService.round_up_to_half_euro(Decimal("77.01")),
        )

    def test_roundUpToHalfEuro_none_returnsNone(self):
        self.assertIsNone(PriceRoundingService.round_up_to_half_euro(None))

    def test_roundUpToHalfEuro_negativeOrZero_keepsTheValue(self):
        self.assertEqual(
            Decimal("-1.25"),
            PriceRoundingService.round_up_to_half_euro(Decimal("-1.25")),
        )
        self.assertEqual(
            Decimal("0.00"),
            PriceRoundingService.round_up_to_half_euro(Decimal("0")),
        )
