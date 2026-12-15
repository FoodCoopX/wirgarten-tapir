import datetime

from django.urls import reverse
from rest_framework import status

from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    NOW,
    TODAY,
    GrowingPeriodFactory,
    MemberFactory,
    PickupLocationFactory,
    ProductFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestSubscriptionListConfigApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, NOW)

    def _get(self):
        return self.client.get(reverse("subscriptions:subscription_list_config"))

    def test_get_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self._get()

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_default_currentPeriodIsDefaultAndPeriodsAreSortedNewestFirst(self):
        self._login_as_admin()
        past_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2022, month=1, day=1),
            end_date=datetime.date(year=2022, month=12, day=31),
        )
        current_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2023, month=1, day=1),
            end_date=datetime.date(year=2023, month=12, day=31),
        )

        response = self._get()

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(current_period.id, response.json()["default_period_id"])
        self.assertEqual(
            [
                {"id": current_period.id, "label": "01.01.2023 - 31.12.2023"},
                {"id": past_period.id, "label": "01.01.2022 - 31.12.2022"},
            ],
            response.json()["periods"],
        )

    def test_get_noCurrentPeriod_oldestPeriodIsDefault(self):
        self._login_as_admin()
        GrowingPeriodFactory.create(start_date=TODAY + datetime.timedelta(days=60))
        oldest_period = GrowingPeriodFactory.create(
            start_date=TODAY + datetime.timedelta(days=10),
            end_date=TODAY + datetime.timedelta(days=50),
        )

        response = self._get()

        self.assertEqual(oldest_period.id, response.json()["default_period_id"])

    def test_get_default_returnsOptionsOfTheOtherFilters(self):
        self._login_as_admin()
        pickup_location = PickupLocationFactory.create(name="Hofladen")
        product_type = ProductTypeFactory.create(
            name="Ernteanteile", order_in_bestellwizard=1
        )
        product = ProductFactory.create(name="M", type=product_type)

        response = self._get()

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(
            [{"id": pickup_location.id, "label": "Hofladen"}],
            response.json()["pickup_locations"],
        )
        self.assertEqual(
            [{"id": product_type.id, "label": "Ernteanteile"}],
            response.json()["product_types"],
        )
        self.assertEqual(
            [{"id": product.id, "label": "M", "product_type_id": product_type.id}],
            response.json()["products"],
        )
        self.assertEqual(
            ["mitglied", "student", "nicht-mitglied"],
            [option["id"] for option in response.json()["membership_types"]],
        )
