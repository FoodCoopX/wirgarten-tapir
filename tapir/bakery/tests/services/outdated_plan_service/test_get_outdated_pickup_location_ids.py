import datetime

from tapir.bakery.services.outdated_plan_service import OutdatedPlanService
from tapir.bakery.tests.factories import (
    BreadDeliveryFactory,
    BreadFactory,
    BreadsPerPickupLocationPerWeekFactory,
    BreadsToBakePerWeekFactory,
    offer_bread_at_pickup_location,
)
from tapir.pickup_locations.tests.factories import (
    create_pickup_location_with_opening_times,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone

YEAR = 2026
WEEK = 11
DAY = 3


class TestGetOutdatedPickupLocationIds(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        # The delivery is on Thursday, 2026-03-12.
        mock_timezone(self, datetime.datetime(2026, 3, 9, 12))
        self.farm = create_pickup_location_with_opening_times([DAY], name="Hof")
        self.market = create_pickup_location_with_opening_times([DAY], name="Markt")
        self.rye = BreadFactory.create(name="Roggen")

    def _create_delivery(self, location, bread=None):
        BreadDeliveryFactory.create(
            year=YEAR, delivery_week=WEEK, pickup_location=location, bread=bread
        )

    def _save_loaves(self, location, bread, count):
        BreadsPerPickupLocationPerWeekFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            pickup_location=location,
            bread=bread,
            count=count,
        )

    def _get_ids(self):
        return OutdatedPlanService.get_outdated_pickup_location_ids(
            YEAR, WEEK, DAY, cache={}
        )

    def test_getOutdatedPickupLocationIds_noPlanSaved_returnsNothing(self):
        self._create_delivery(self.farm)

        self.assertEqual(self._get_ids(), set())

    def test_getOutdatedPickupLocationIds_nothingChanged_returnsNothing(self):
        self._create_delivery(self.farm)
        self._create_delivery(self.market, bread=self.rye)
        self._save_loaves(self.farm, self.rye, 1)
        self._save_loaves(self.market, self.rye, 1)

        self.assertEqual(self._get_ids(), set())

    def test_getOutdatedPickupLocationIds_newDelivery_returnsItsPickupLocation(self):
        self._create_delivery(self.farm)
        self._create_delivery(self.market)
        self._save_loaves(self.farm, self.rye, 1)

        self.assertEqual(self._get_ids(), {self.market.id})

    def test_getOutdatedPickupLocationIds_deliveryGone_returnsItsPickupLocation(self):
        self._save_loaves(self.farm, self.rye, 1)

        self.assertEqual(self._get_ids(), {self.farm.id})

    def test_getOutdatedPickupLocationIds_otherBreadChosenSince_returnsThePickupLocation(
        self,
    ):
        spelt = BreadFactory.create(name="Dinkel")
        offer_bread_at_pickup_location(spelt, self.farm, year=YEAR, delivery_week=WEEK)
        self._create_delivery(self.farm, bread=spelt)
        self._save_loaves(self.farm, self.rye, 1)

        self.assertEqual(self._get_ids(), {self.farm.id})

    def test_getOutdatedPickupLocationIds_chosenBreadNotBakedThatDay_returnsNothing(
        self,
    ):
        self._create_delivery(self.farm, bread=BreadFactory.create(name="Dinkel"))
        self._save_loaves(self.farm, self.rye, 1)

        self.assertEqual(self._get_ids(), set())

    def test_getOutdatedPickupLocationIds_dayIsPast_returnsNothing(self):
        mock_timezone(self, datetime.datetime(2026, 3, 13, 12))
        self._create_delivery(self.farm)
        self._create_delivery(self.market)
        self._save_loaves(self.farm, self.rye, 1)

        self.assertEqual(self._get_ids(), set())

    def test_getOutdatedPickupLocationIds_pickupLocationMovedToTheDay_returnsAll(self):
        # The market's loaves were planned for the day it was delivered before.
        self._create_delivery(self.farm)
        self._create_delivery(self.market)
        self._save_loaves(self.farm, self.rye, 1)
        self._save_loaves(self.market, self.rye, 1)
        BreadsToBakePerWeekFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            delivery_day=DAY,
            bread=self.rye,
            quantity=3,
            remaining=2,
        )

        self.assertEqual(self._get_ids(), {self.farm.id, self.market.id})
