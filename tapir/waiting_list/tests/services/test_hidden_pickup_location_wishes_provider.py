import datetime

from tapir.waiting_list.services.hidden_pickup_location_wishes_provider import (
    HiddenPickupLocationWishesProvider,
)
from tapir.waiting_list.tests.factories import WaitingListEntryFactory
from tapir.wirgarten.models import PickupLocation, WaitingListPickupLocationWish
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, PickupLocationFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestHiddenPickupLocationWishesProvider(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, now=datetime.datetime(year=2026, month=6, day=1))
        GrowingPeriodFactory.create(start_date=datetime.date(2026, 1, 1))
        self.entry = WaitingListEntryFactory.create(desired_start_date=None)

    def _create_wish(self, priority: int = 1, **kwargs) -> PickupLocation:
        pickup_location = PickupLocationFactory.create(**kwargs)
        WaitingListPickupLocationWish.objects.create(
            waiting_list_entry=self.entry,
            pickup_location=pickup_location,
            priority=priority,
        )
        return pickup_location

    def _get_wishes(self) -> list[PickupLocation]:
        return list(
            HiddenPickupLocationWishesProvider.get_hidden_pickup_location_wishes(
                waiting_list_entry=self.entry, cache={}
            )
        )

    def test_getHiddenPickupLocationWishes_default_returnsOnlyTheHiddenWishes(self):
        hidden_wish = self._create_wish(priority=1, hidden_in_bestell_wizard=True)
        self._create_wish(priority=2, hidden_in_bestell_wizard=False)
        PickupLocationFactory.create(hidden_in_bestell_wizard=True)

        self.assertEqual([hidden_wish], self._get_wishes())

    def test_getHiddenPickupLocationWishes_noHiddenWish_returnsNothing(self):
        self._create_wish(hidden_in_bestell_wizard=False)

        self.assertEqual([], self._get_wishes())

    def test_getHiddenPickupLocationWishes_hiddenWishClosedBeforeContractStart_returnsNothing(
        self,
    ):
        self._create_wish(
            hidden_in_bestell_wizard=True, end_date=datetime.date(2026, 5, 31)
        )

        self.assertEqual([], self._get_wishes())
