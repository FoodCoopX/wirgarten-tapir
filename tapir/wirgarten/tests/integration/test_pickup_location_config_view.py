import datetime

from django.test import RequestFactory
from django.urls import reverse

from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    PickupLocationFactory,
    GrowingPeriodFactory,
    ProductCapacityFactory,
    PickupLocationCapabilityFactory,
)
from tapir.wirgarten.service.get_next_delivery_date import get_next_delivery_date
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.views.pickup_location_config import PickupLocationCfgView


class TestPickupLocationCfgView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.active = PickupLocationFactory.create(name="active")
        self.future = PickupLocationFactory.create(
            name="future", start_date=datetime.date(2099, 1, 5)
        )
        self.decommissioned = PickupLocationFactory.create(
            name="decommissioned", end_date=datetime.date(2000, 1, 30)
        )

    def _filtered_names(self, **query):
        view = PickupLocationCfgView()
        view.request = RequestFactory().get(
            reverse("wirgarten:pickup_locations"), query
        )
        return {
            pickup_location.name
            for pickup_location in view.get_filtered_pickup_locations(cache={})
        }

    def test_getFilteredPickupLocations_default_returnsCurrentAndFutureButNotEnded(
        self,
    ):
        self.assertEqual({"active", "future"}, self._filtered_names())

    def test_getFilteredPickupLocations_showEnded_includesDecommissioned(self):
        self.assertEqual(
            {"active", "future", "decommissioned"},
            self._filtered_names(show_ended="on"),
        )

    def test_getFilteredPickupLocations_searchByName_returnsMatchingPickupLocation(
        self,
    ):
        self.assertEqual({"active"}, self._filtered_names(search="active"))

    def test_getFilteredPickupLocations_searchByStreet_returnsMatchingPickupLocation(
        self,
    ):
        PickupLocationFactory.create(name="other", street="Sonnenweg 2")
        self.assertEqual({"other"}, self._filtered_names(search="Sonnenweg"))

    def test_getContextData_onlyFutureGrowingPeriod_showsCapacitiesForNextGrowingPeriod(
        self,
    ):
        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(2099, 4, 1)
        )
        product_capacity = ProductCapacityFactory.create(period=growing_period)
        PickupLocationCapabilityFactory.create(
            pickup_location=self.active,
            product_type=product_capacity.product_type,
            max_capacity=20,
        )
        view = PickupLocationCfgView()
        view.request = RequestFactory().get(reverse("wirgarten:pickup_locations"))

        context = view.get_context_data()

        self.assertEqual(
            get_next_delivery_date(reference_date=datetime.date(2099, 4, 1), cache={}),
            context["capacity_reference_date"],
        )
        active_location = next(
            pickup_location
            for pickup_location in context["pickup_locations"]
            if pickup_location["id"] == self.active.id
        )
        self.assertEqual(
            [(product_capacity.product_type.name, 20)],
            [
                (capability["name"], capability["max_capacity"])
                for capability in active_location["capabilities"]
            ],
        )
