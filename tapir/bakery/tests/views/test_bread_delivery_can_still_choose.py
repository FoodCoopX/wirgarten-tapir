import datetime

from django.urls import reverse

from tapir.bakery.tests.factories import BreadDeliveryFactory
from tapir.pickup_locations.tests.factories import (
    create_pickup_location_with_opening_times,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestBreadDeliveryCanStillChoose(TapirIntegrationTest):
    """The delivery is on Thursday, 2026-03-12; the day before is past the deadline."""

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.delivery = BreadDeliveryFactory.create(
            year=2026,
            delivery_week=11,
            pickup_location=create_pickup_location_with_opening_times([3]),
            bread=None,
        )

    def _get_can_still_choose(self, user, today):
        mock_timezone(self, datetime.datetime.combine(today, datetime.time(12)))
        self.client.force_login(user)
        response = self.client.get(
            reverse("bakery:bread-deliveries-detail", args=[self.delivery.id])
        )
        return response.data["can_still_choose"]

    def test_get_memberAfterTheDeadline_canNoLongerChoose(self):
        self.assertFalse(
            self._get_can_still_choose(
                self.delivery.subscription.member, datetime.date(2026, 3, 11)
            )
        )

    def test_get_staffAfterTheDeadline_canStillChoose(self):
        self.assertTrue(
            self._get_can_still_choose(
                MemberFactory.create(is_superuser=True), datetime.date(2026, 3, 11)
            )
        )

    def test_get_staffOnTheDeliveryDay_canNoLongerChoose(self):
        self.assertFalse(
            self._get_can_still_choose(
                MemberFactory.create(is_superuser=True), datetime.date(2026, 3, 12)
            )
        )
