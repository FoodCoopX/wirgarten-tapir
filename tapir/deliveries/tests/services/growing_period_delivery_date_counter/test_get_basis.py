import datetime
from unittest.mock import patch, MagicMock

from tapir.deliveries.dataclasses import GrowingPeriodDeliveryBasis
from tapir.deliveries.services.growing_period_delivery_date_counter import (
    GrowingPeriodDeliveryDateCounter,
)
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, ProductTypeFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    GrowingPeriodDeliveryDateCounter,
    "count_delivery_dates_in_growing_period",
    autospec=True,
    return_value=48,
)
@patch.object(
    MemberPickupLocationGetter,
    "get_member_pickup_location_id_from_cache",
    autospec=True,
    return_value="test_pickup_location_id",
)
@patch.object(TapirCache, "get_growing_period_at_date", autospec=True)
class TestGetBasis(TapirUnitTest):
    REFERENCE_DATE = datetime.date(year=2027, month=5, day=6)

    @classmethod
    def _get_basis(cls, cache: dict) -> GrowingPeriodDeliveryBasis:
        return GrowingPeriodDeliveryDateCounter.get_basis(
            member_id="test_member_id",
            product_type=ProductTypeFactory.build(id="test_product_type_id"),
            reference_date=cls.REFERENCE_DATE,
            cache=cache,
        )

    def test_getBasis_growingPeriodAndPickupLocationKnown_returnsMonthsAndDeliveryDates(
        self,
        mock_get_growing_period_at_date: MagicMock,
        mock_get_member_pickup_location_id_from_cache: MagicMock,
        mock_count_delivery_dates_in_growing_period: MagicMock,
    ):
        growing_period = GrowingPeriodFactory.build(
            start_date=datetime.date(year=2027, month=3, day=1),
            end_date=datetime.date(year=2028, month=2, day=29),
        )
        mock_get_growing_period_at_date.return_value = growing_period
        cache = {}

        basis = self._get_basis(cache=cache)

        self.assertEqual(
            GrowingPeriodDeliveryBasis(
                number_of_months=12, number_of_delivery_dates=48
            ),
            basis,
        )
        mock_get_growing_period_at_date.assert_called_once_with(
            reference_date=self.REFERENCE_DATE, cache=cache
        )
        mock_get_member_pickup_location_id_from_cache.assert_called_once_with(
            member_id="test_member_id", reference_date=self.REFERENCE_DATE, cache=cache
        )
        mock_count_delivery_dates_in_growing_period.assert_called_once()
        call_kwargs = mock_count_delivery_dates_in_growing_period.call_args.kwargs
        self.assertEqual("test_pickup_location_id", call_kwargs["pickup_location_id"])
        self.assertEqual(growing_period, call_kwargs["growing_period"])

    def test_getBasis_noGrowingPeriod_returnsZeroDeliveryDates(
        self,
        mock_get_growing_period_at_date: MagicMock,
        _: MagicMock,
        mock_count_delivery_dates_in_growing_period: MagicMock,
    ):
        mock_get_growing_period_at_date.return_value = None

        self.assertEqual(
            GrowingPeriodDeliveryBasis(number_of_months=0, number_of_delivery_dates=0),
            self._get_basis(cache={}),
        )
        mock_count_delivery_dates_in_growing_period.assert_not_called()

    def test_getBasis_noPickupLocation_returnsZeroDeliveryDates(
        self,
        mock_get_growing_period_at_date: MagicMock,
        mock_get_member_pickup_location_id_from_cache: MagicMock,
        mock_count_delivery_dates_in_growing_period: MagicMock,
    ):
        mock_get_growing_period_at_date.return_value = GrowingPeriodFactory.build()
        mock_get_member_pickup_location_id_from_cache.return_value = None

        self.assertEqual(
            GrowingPeriodDeliveryBasis(number_of_months=0, number_of_delivery_dates=0),
            self._get_basis(cache={}),
        )
        mock_count_delivery_dates_in_growing_period.assert_not_called()
