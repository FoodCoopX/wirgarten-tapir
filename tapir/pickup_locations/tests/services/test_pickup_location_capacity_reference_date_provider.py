import datetime
from unittest.mock import patch, Mock, call

from tapir.pickup_locations.services import (
    pickup_location_capacity_reference_date_provider,
)
from tapir.pickup_locations.services.pickup_location_capacity_reference_date_provider import (
    PickupLocationCapacityReferenceDateProvider,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.tests.factories import GrowingPeriodFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(TapirCache, "get_first_growing_period_starting_after")
@patch.object(TapirCache, "get_growing_period_at_date")
@patch.object(
    pickup_location_capacity_reference_date_provider, "get_next_delivery_date"
)
class TestPickupLocationCapacityReferenceDateProvider(TapirUnitTest):
    def test_getReferenceDate_growingPeriodRunningAtNextDelivery_returnsNextDeliveryDate(
        self,
        mock_get_next_delivery_date: Mock,
        mock_get_growing_period_at_date: Mock,
        mock_get_first_growing_period_starting_after: Mock,
    ):
        mock_get_next_delivery_date.return_value = datetime.date(2026, 12, 17)
        mock_get_growing_period_at_date.return_value = GrowingPeriodFactory.build()
        cache = {}

        result = PickupLocationCapacityReferenceDateProvider.get_reference_date(
            cache=cache
        )

        self.assertEqual(datetime.date(2026, 12, 17), result)
        mock_get_growing_period_at_date.assert_called_once_with(
            reference_date=datetime.date(2026, 12, 17), cache=cache
        )
        mock_get_first_growing_period_starting_after.assert_not_called()

    def test_getReferenceDate_noGrowingPeriodRunningAtNextDelivery_returnsFirstDeliveryOfNextGrowingPeriod(
        self,
        mock_get_next_delivery_date: Mock,
        mock_get_growing_period_at_date: Mock,
        mock_get_first_growing_period_starting_after: Mock,
    ):
        mock_get_next_delivery_date.side_effect = [
            datetime.date(2026, 12, 17),
            datetime.date(2027, 4, 1),
        ]
        mock_get_growing_period_at_date.return_value = None
        mock_get_first_growing_period_starting_after.return_value = (
            GrowingPeriodFactory.build(start_date=datetime.date(2027, 3, 29))
        )
        cache = {}

        result = PickupLocationCapacityReferenceDateProvider.get_reference_date(
            cache=cache
        )

        self.assertEqual(datetime.date(2027, 4, 1), result)
        mock_get_first_growing_period_starting_after.assert_called_once_with(
            reference_date=datetime.date(2026, 12, 17), cache=cache
        )
        self.assertEqual(
            [
                call(cache=cache),
                call(reference_date=datetime.date(2027, 3, 29), cache=cache),
            ],
            mock_get_next_delivery_date.call_args_list,
        )

    def test_getReferenceDate_noCurrentOrFutureGrowingPeriod_returnsNextDeliveryDate(
        self,
        mock_get_next_delivery_date: Mock,
        mock_get_growing_period_at_date: Mock,
        mock_get_first_growing_period_starting_after: Mock,
    ):
        mock_get_next_delivery_date.return_value = datetime.date(2026, 12, 17)
        mock_get_growing_period_at_date.return_value = None
        mock_get_first_growing_period_starting_after.return_value = None

        result = PickupLocationCapacityReferenceDateProvider.get_reference_date(
            cache={}
        )

        self.assertEqual(datetime.date(2026, 12, 17), result)
