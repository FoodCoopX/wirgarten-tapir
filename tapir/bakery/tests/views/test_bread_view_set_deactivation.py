import datetime

from django.urls import reverse
from rest_framework import status

from tapir.bakery.tests.factories import BreadDeliveryFactory, BreadFactory
from tapir.pickup_locations.tests.factories import (
    create_pickup_location_with_opening_times,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestBreadViewSetDeactivation(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, datetime.datetime(2026, 3, 11, 12))
        self.bread = BreadFactory.create(name="Roggenbrot")
        self.choice = BreadDeliveryFactory.create(
            year=2026,
            delivery_week=12,
            pickup_location=create_pickup_location_with_opening_times(open_days=[2]),
            bread=self.bread,
        )

    def _login(self, is_superuser):
        self.client.force_login(MemberFactory.create(is_superuser=is_superuser))

    def _patch(self, data):
        return self.client.patch(
            reverse("bakery:breads-list-detail", args=[self.bread.id]),
            data,
            content_type="application/json",
        )

    def _get_upcoming_choices(self):
        return self.client.get(
            reverse("bakery:breads-list-upcoming-choices", args=[self.bread.id])
        )

    def test_patch_breadDeactivated_savesAllFieldsAndClearsUpcomingChoices(self):
        self._login(is_superuser=True)

        response = self._patch({"name": "Altbrot", "is_active": False})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["is_active"])
        self.bread.refresh_from_db()
        self.assertEqual(self.bread.name, "Altbrot")
        self.assertFalse(self.bread.is_active)
        self.choice.refresh_from_db()
        self.assertIsNone(self.choice.bread_id)

    def test_patch_breadStaysActive_keepsTheChoices(self):
        self._login(is_superuser=True)

        for data in ({"name": "Altbrot"}, {"is_active": True}):
            with self.subTest(data=data):
                response = self._patch(data)

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.choice.refresh_from_db()
                self.assertEqual(self.choice.bread_id, self.bread.id)

    def test_patch_minimumCleared_removesTheStoredValue(self):
        self.bread.min_pieces = 12
        self.bread.save()
        self._login(is_superuser=True)

        response = self._patch({"min_pieces": None})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.bread.refresh_from_db()
        self.assertIsNone(self.bread.min_pieces)

    def test_getUpcomingChoices_default_returnsTheCount(self):
        self._login(is_superuser=True)

        response = self._get_upcoming_choices()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"count": 1})

    def test_getUpcomingChoices_loggedInAsNormalMember_returns403(self):
        self._login(is_superuser=False)

        response = self._get_upcoming_choices()

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
