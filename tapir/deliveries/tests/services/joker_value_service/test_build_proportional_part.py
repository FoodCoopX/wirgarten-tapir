import datetime
from decimal import Decimal
from unittest.mock import patch, MagicMock

from tapir.deliveries.config import (
    JOKER_CREDIT_CALCULATION_MODE_PER_GROWING_PERIOD,
    JOKER_CREDIT_CALCULATION_MODE_PER_MONTH,
)
from tapir.deliveries.services.joker_value_service import JokerValueService
from tapir.utils.dataclasses import CalculationPart
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.models import ProductType
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import ProductTypeFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    JokerValueService,
    "_build_per_growing_period_part",
    autospec=True,
    return_value=CalculationPart(explanation="per growing period", value=Decimal(2)),
)
@patch.object(
    JokerValueService,
    "_build_per_month_part",
    autospec=True,
    return_value=CalculationPart(explanation="per month", value=Decimal(1)),
)
class TestBuildProportionalPart(TapirUnitTest):
    DELIVERY_DATE = datetime.date(year=2027, month=5, day=6)

    @staticmethod
    def _build_cache(mode: str) -> dict:
        cache = {}
        mock_parameter_value(
            cache=cache, key=ParameterKeys.JOKERS_CREDIT_CALCULATION_MODE, value=mode
        )
        return cache

    @classmethod
    def _build_part(cls, product_type: ProductType, cache: dict) -> CalculationPart:
        return JokerValueService._build_proportional_part(
            name="Gemüse M",
            monthly_amount=Decimal(95),
            member_id="test_member_id",
            product_type=product_type,
            delivery_date=cls.DELIVERY_DATE,
            cache=cache,
        )

    def test_buildProportionalPart_perMonthMode_returnsPerMonthPart(
        self,
        mock_build_per_month_part: MagicMock,
        mock_build_per_growing_period_part: MagicMock,
    ):
        product_type = ProductTypeFactory.build()
        cache = self._build_cache(JOKER_CREDIT_CALCULATION_MODE_PER_MONTH)

        part = self._build_part(product_type=product_type, cache=cache)

        self.assertEqual("per month", part.explanation)
        mock_build_per_month_part.assert_called_once_with(
            name="Gemüse M",
            monthly_amount=Decimal(95),
            member_id="test_member_id",
            product_type=product_type,
            delivery_date=self.DELIVERY_DATE,
            cache=cache,
        )
        mock_build_per_growing_period_part.assert_not_called()

    def test_buildProportionalPart_perGrowingPeriodMode_returnsPerGrowingPeriodPart(
        self,
        mock_build_per_month_part: MagicMock,
        mock_build_per_growing_period_part: MagicMock,
    ):
        product_type = ProductTypeFactory.build()
        cache = self._build_cache(JOKER_CREDIT_CALCULATION_MODE_PER_GROWING_PERIOD)

        part = self._build_part(product_type=product_type, cache=cache)

        self.assertEqual("per growing period", part.explanation)
        mock_build_per_growing_period_part.assert_called_once_with(
            name="Gemüse M",
            monthly_amount=Decimal(95),
            member_id="test_member_id",
            product_type=product_type,
            delivery_date=self.DELIVERY_DATE,
            cache=cache,
        )
        mock_build_per_month_part.assert_not_called()
