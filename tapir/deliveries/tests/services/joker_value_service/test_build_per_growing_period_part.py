import datetime
from decimal import Decimal
from unittest.mock import patch, MagicMock

from tapir.deliveries.dataclasses import GrowingPeriodDeliveryBasis
from tapir.deliveries.services.growing_period_delivery_date_counter import (
    GrowingPeriodDeliveryDateCounter,
)
from tapir.deliveries.services.joker_value_service import JokerValueService
from tapir.utils.dataclasses import CalculationPart
from tapir.wirgarten.tests.factories import ProductTypeFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(GrowingPeriodDeliveryDateCounter, "get_basis", autospec=True)
class TestBuildPerGrowingPeriodPart(TapirUnitTest):
    DELIVERY_DATE = datetime.date(year=2027, month=5, day=6)

    @classmethod
    def _build_part(cls, cache: dict) -> CalculationPart:
        return JokerValueService._build_per_growing_period_part(
            name="Gemüse M",
            monthly_amount=Decimal(95),
            member_id="test_member_id",
            product_type=ProductTypeFactory.build(id="test_product_type_id"),
            delivery_date=cls.DELIVERY_DATE,
            cache=cache,
        )

    def test_buildPerGrowingPeriodPart_default_returnsMonthlyPriceTimesMonthsDividedByDeliveryDates(
        self, mock_get_basis: MagicMock
    ):
        mock_get_basis.return_value = GrowingPeriodDeliveryBasis(
            number_of_months=12, number_of_delivery_dates=48
        )
        cache = {}

        part = self._build_part(cache=cache)

        self.assertEqual(Decimal("23.75"), part.value)
        self.assertEqual(
            "Gemüse M: 95,00 € monatlich × 12 Monate ÷ 48 Liefertermine der Vertragsperiode = 23,75 €",
            part.explanation,
        )
        mock_get_basis.assert_called_once()
        self.assertEqual(
            self.DELIVERY_DATE, mock_get_basis.call_args.kwargs["reference_date"]
        )

    def test_buildPerGrowingPeriodPart_noDeliveryDates_returnsZero(
        self, mock_get_basis: MagicMock
    ):
        mock_get_basis.return_value = GrowingPeriodDeliveryBasis(
            number_of_months=0, number_of_delivery_dates=0
        )

        part = self._build_part(cache={})

        self.assertEqual(Decimal(0), part.value)
        self.assertEqual(
            "Gemüse M: keine Liefertermine in der Vertragsperiode = 0,00 €",
            part.explanation,
        )
