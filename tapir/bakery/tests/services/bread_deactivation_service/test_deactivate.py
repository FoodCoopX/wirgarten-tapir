import datetime

from tapir.bakery.services.bread_deactivation_service import (
    BreadDeactivationService,
)
from tapir.bakery.tests.factories import BreadDeliveryFactory, BreadFactory
from tapir.pickup_locations.tests.factories import (
    create_pickup_location_with_opening_times,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone

FROZEN_DATE = datetime.date(2026, 3, 11)  # Wednesday, week 11


class TestDeactivate(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, datetime.datetime.combine(FROZEN_DATE, datetime.time(12)))
        self.bread = BreadFactory.create(name="Roggenbrot")

    def _choice(self, week, day, year=2026, bread=None):
        return BreadDeliveryFactory.create(
            year=year,
            delivery_week=week,
            pickup_location=create_pickup_location_with_opening_times(open_days=[day]),
            bread=bread or self.bread,
        )

    def test_deactivate_default_breadIsInactive(self):
        BreadDeactivationService.deactivate(self.bread, actor=None, cache={})

        self.bread.refresh_from_db()
        self.assertFalse(self.bread.is_active)

    def test_deactivate_upcomingDeliveryDays_clearsTheChoices(self):
        choices = [
            self._choice(week=11, day=4),
            self._choice(week=12, day=2),
            self._choice(week=1, day=2, year=2027),
        ]

        self.assertEqual(
            BreadDeactivationService.deactivate(self.bread, actor=None, cache={}),
            len(choices),
        )
        for choice in choices:
            choice.refresh_from_db()
            self.assertIsNone(choice.bread_id)

    def test_deactivate_todayOrAnEarlierDay_keepsTheChoice(self):
        choices = [
            self._choice(week=10, day=4),
            self._choice(week=11, day=1),
            self._choice(week=11, day=2),
        ]

        self.assertEqual(
            BreadDeactivationService.deactivate(self.bread, actor=None, cache={}), 0
        )
        for choice in choices:
            choice.refresh_from_db()
            self.assertEqual(choice.bread_id, self.bread.id)

    def test_deactivate_choiceOfAnotherBread_keepsTheChoice(self):
        other_bread = BreadFactory.create(name="Dinkelbrot")
        choice = self._choice(week=12, day=2, bread=other_bread)

        BreadDeactivationService.deactivate(self.bread, actor=None, cache={})

        choice.refresh_from_db()
        self.assertEqual(choice.bread_id, other_bread.id)
