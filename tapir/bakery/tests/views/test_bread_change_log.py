from django.urls import reverse
from rest_framework import status

from tapir.bakery.models import (
    AvailableBreadsForDeliveryDay,
    BreadChoiceChangedLogEntry,
    PreferredBreadsChangedLogEntry,
)
from tapir.bakery.tests.factories import (
    AvailableBreadsForDeliveryDayFactory,
    BreadDeliveryFactory,
    BreadFactory,
)
from tapir.pickup_locations.tests.factories import (
    create_pickup_location_with_opening_times,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

YEAR = 2099
WEEK = 12
DAY = 2


class TestBreadChangeLog(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.admin = MemberFactory.create(is_superuser=True)
        self.client.force_login(self.admin)
        self.rye = BreadFactory.create(name="Roggenbrot")
        self.spelt = BreadFactory.create(name="Dinkelbrot")
        for bread in (self.rye, self.spelt):
            AvailableBreadsForDeliveryDayFactory.create(
                year=YEAR, delivery_week=WEEK, delivery_day=DAY, bread=bread
            )
        self.delivery = BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            pickup_location=create_pickup_location_with_opening_times(open_days=[DAY]),
            bread=self.rye,
        )
        self.member = self.delivery.subscription.member

    def _choose(self, bread_id):
        response = self.client.patch(
            reverse("bakery:bread-deliveries-detail", args=[self.delivery.id]),
            {"bread": bread_id},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def _set_favourites(self, breads):
        response = self.client.post(
            reverse("bakery:preferred-breads-bulk-update", args=[self.member.id]),
            {"breads": [bread.id for bread in breads]},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def _assert_choice_log(self, new_bread_name):
        entry = BreadChoiceChangedLogEntry.objects.get()
        self.assertEqual(entry.user_id, self.member.id)
        self.assertEqual(entry.actor_id, self.admin.id)
        self.assertEqual((entry.year, entry.delivery_week), (YEAR, WEEK))
        self.assertEqual(entry.old_bread_name, "Roggenbrot")
        self.assertEqual(entry.new_bread_name, new_bread_name)
        return entry

    def test_patch_otherBreadChosen_logsTheChange(self):
        self._choose(self.spelt.id)

        entry = self._assert_choice_log("Dinkelbrot")
        self.assertIn("Roggenbrot -> Dinkelbrot", entry.render())

    def test_patch_sameBreadChosen_logsNothing(self):
        self._choose(self.rye.id)

        self.assertFalse(BreadChoiceChangedLogEntry.objects.exists())

    def test_post_breadNoLongerBaked_logsTheClearedChoice(self):
        entry = AvailableBreadsForDeliveryDay.objects.get(bread=self.rye)
        response = self.client.post(
            reverse("bakery:breads-for-delivery-list"),
            {
                "year": entry.year,
                "delivery_week": entry.delivery_week,
                "delivery_day": entry.delivery_day,
                "bread_id": self.rye.id,
                "is_active": False,
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("keine Auswahl", self._assert_choice_log("").render())

    def test_patch_breadDeactivated_logsTheClearedChoice(self):
        self.client.patch(
            reverse("bakery:breads-list-detail", args=[self.rye.id]),
            {"is_active": False},
            content_type="application/json",
        )

        self._assert_choice_log("")

    def test_post_favouritesChanged_logsTheChangeOnce(self):
        self._set_favourites([self.rye, self.spelt])
        self._set_favourites([self.spelt, self.rye])

        entry = PreferredBreadsChangedLogEntry.objects.get()
        self.assertEqual(entry.user_id, self.member.id)
        self.assertEqual(entry.actor_id, self.admin.id)
        self.assertIn("keine -> Dinkelbrot, Roggenbrot", entry.render())
