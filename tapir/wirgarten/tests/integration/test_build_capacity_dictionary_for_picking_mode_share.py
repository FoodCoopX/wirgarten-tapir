import datetime
from unittest.mock import patch, Mock

from tapir.pickup_locations.services.pickup_location_capacity_mode_share_checker import (
    PickupLocationCapacityModeShareChecker,
)
from tapir.wirgarten.forms.pickup_location import (
    build_capacity_dictionary_for_picking_mode_share,
)
from tapir.wirgarten.tests.factories import (
    PickupLocationFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(PickupLocationCapacityModeShareChecker, "get_capacity_usage_at_date")
class TestBuildCapacityDictionaryForPickingModeShare(TapirIntegrationTest):
    def setUp(self):
        super().setUp()
        self.pickup_location = PickupLocationFactory.create()
        self.product_type = ProductTypeFactory.create()
        self.capa = {
            "pickup_location_id": self.pickup_location.id,
            "product_type_id": self.product_type.id,
            "max_capacity": 20,
            "product_type__name": self.product_type.name,
            "product_type__icon_link": None,
        }

    def test_buildCapacityDictionaryForPickingModeShare_usageGrowsNextWeek_returnsPositiveDiffAndCalendarWeekOfNextWeek(
        self, mock_get_capacity_usage_at_date: Mock
    ):
        mock_get_capacity_usage_at_date.side_effect = [10, 12.5]
        cache = {}

        result = build_capacity_dictionary_for_picking_mode_share(
            capa=self.capa, reference_date=datetime.date(2026, 12, 17), cache=cache
        )

        self.assertEqual(10, result["current_capacity"])
        self.assertEqual("+ 2.5", result["next_capacity_diff"])
        self.assertEqual(52, result["next_capacity_diff_calendar_week"])
        self.assertEqual(
            [datetime.date(2026, 12, 17), datetime.date(2026, 12, 24)],
            [
                usage_call.kwargs["reference_date"]
                for usage_call in mock_get_capacity_usage_at_date.call_args_list
            ],
        )

    def test_buildCapacityDictionaryForPickingModeShare_usageUnchangedNextWeek_returnsNoDiff(
        self, mock_get_capacity_usage_at_date: Mock
    ):
        mock_get_capacity_usage_at_date.return_value = 10

        result = build_capacity_dictionary_for_picking_mode_share(
            capa=self.capa, reference_date=datetime.date(2026, 12, 17), cache={}
        )

        self.assertEqual("", result["next_capacity_diff"])
