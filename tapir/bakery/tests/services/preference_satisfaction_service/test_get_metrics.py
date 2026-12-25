from tapir.bakery.services.preference_satisfaction_service import (
    PreferenceSatisfactionService,
)
from tapir.bakery.tests.factories import (
    BreadDeliveryFactory,
    BreadFactory,
    BreadsPerPickupLocationPerWeekFactory,
    PreferredBreadFactory,
)
from tapir.pickup_locations.tests.factories import (
    create_pickup_location_with_opening_times,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

YEAR = 2026
WEEK = 11
DAY = 3


class TestGetMetrics(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.location = create_pickup_location_with_opening_times([DAY], name="Hof")
        self.rye = BreadFactory.create(name="Roggen")
        self.spelt = BreadFactory.create(name="Dinkel")

    def _create_slot(self, last_name, bread=None, favourites=()):
        delivery = BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            pickup_location=self.location,
            bread=bread,
            subscription__member__last_name=last_name,
        )
        if favourites:
            PreferredBreadFactory.create(
                member=delivery.subscription.member
            ).breads.set(favourites)
        return delivery

    def _save_loaves(self, bread, count):
        BreadsPerPickupLocationPerWeekFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            pickup_location=self.location,
            bread=bread,
            count=count,
        )

    def _get_locations(self, distribution=None):
        return PreferenceSatisfactionService.get_metrics(
            year=YEAR,
            delivery_week=WEEK,
            delivery_day=DAY,
            cache={},
            distribution=distribution,
        )["locations"]

    def test_getMetrics_flexibleMemberComesFirst_leavesTheOnlyFavouriteToTheOther(self):
        self._create_slot("A", favourites=[self.rye, self.spelt])
        self._create_slot("B", favourites=[self.rye])
        self._create_slot("C", favourites=[self.spelt, self.rye])
        self._save_loaves(self.rye, 1)
        self._save_loaves(self.spelt, 2)

        (metrics,) = self._get_locations()

        self.assertEqual(metrics["got_favorite"], 3)
        self.assertEqual(metrics["satisfied_percentage"], 100)

    def test_getMetrics_moreWishesThanLoaves_countsTheUnmetOnes(self):
        self._create_slot("A", favourites=[self.rye])
        self._create_slot("B", favourites=[self.rye])
        self._create_slot("C")
        self._save_loaves(self.rye, 1)
        self._save_loaves(self.spelt, 2)

        (metrics,) = self._get_locations()

        self.assertEqual(metrics["got_favorite"], 1)
        self.assertEqual(metrics["no_match"], 1)
        self.assertEqual(metrics["no_favorites"], 1)
        self.assertEqual(metrics["satisfied"], 2)

    def test_getMetrics_chosenBreadNotDeliveredThere_countsAsUnmet(self):
        self._create_slot("A", bread=self.rye)
        self._save_loaves(self.spelt, 1)

        (metrics,) = self._get_locations()

        self.assertEqual(metrics["directly_chosen"], 0)
        self.assertEqual(metrics["no_match"], 1)

    def test_getMetrics_noPlanSaved_returnsNoLocations(self):
        self._create_slot("A", favourites=[self.rye])

        self.assertEqual(self._get_locations(), [])

    def test_getMetrics_distributionOfAPreview_isUsedInsteadOfTheSavedPlan(self):
        self._create_slot("A", favourites=[self.rye])
        self._save_loaves(self.spelt, 1)

        (metrics,) = self._get_locations({(self.rye.id, self.location.id): 1})

        self.assertEqual(metrics["got_favorite"], 1)
