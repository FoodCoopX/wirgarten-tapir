import datetime
from unittest.mock import patch

from django.core.cache import cache
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework import status

from tapir.bakery.models import (
    AvailableBreadsForDeliveryDay,
    PreferredBread,
)
from tapir.bakery.tests.factories import (
    BreadSubscriptionFactory,
    AvailableBreadsForDeliveryDayFactory,
    BreadDeliveryFactory,
    BreadFactory,
    BreadGroupFactory,
    BreadsPerPickupLocationPerWeekFactory,
)
from tapir.bakery.solver import PickupLocationInfo, solver_input_fingerprint
from tapir.bakery.views import _solver_cache_key
from tapir.pickup_locations.tests.factories import (
    create_pickup_location_with_opening_times,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    PickupLocationFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone

YEAR = 2026
WEEK = 11
DAY = 3

# Solver results wait in the cache between two requests. Under xdist all workers
# share one Redis, and every other worker's setUp runs cache.clear() on it.
process_local_cache = override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)


class TestAvailableBreadsForDeliveryListViewGet(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.url = reverse("bakery:breads-for-delivery-list")

    def test_get_noBreads_returnsEmptyList(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["breads"], [])
        self.assertEqual(response.data["year"], YEAR)
        self.assertEqual(response.data["delivery_week"], WEEK)
        self.assertEqual(response.data["delivery_day"], DAY)

    def test_get_default_saysWhetherTheDayIsOver(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        for year, is_over in ((2020, True), (2099, False)):
            with self.subTest(year=year):
                response = self.client.get(
                    self.url,
                    {"year": year, "delivery_week": WEEK, "delivery_day": DAY},
                )

                self.assertEqual(response.data["delivery_day_is_over"], is_over)

    def test_get_groupedBreads_doNotCostAQueryEach(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        group = BreadGroupFactory.create()

        def add_grouped_bread():
            AvailableBreadsForDeliveryDayFactory.create(
                year=YEAR,
                delivery_week=WEEK,
                delivery_day=DAY,
                bread=BreadFactory.create(group=group),
            )

        def count_queries():
            with CaptureQueriesContext(connection) as queries:
                response = self.client.get(
                    self.url,
                    {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
                )
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            return len(queries)

        add_grouped_bread()
        count_queries()  # warms the per-process caches
        with_one = count_queries()
        add_grouped_bread()
        add_grouped_bread()

        self.assertEqual(count_queries(), with_one)

    def test_get_withBreads_returnsSortedByName(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        bread_z = BreadFactory.create(name="Zopf", is_active=True)
        bread_a = BreadFactory.create(name="Anisbrot", is_active=True)

        AvailableBreadsForDeliveryDayFactory.create(
            year=YEAR, delivery_week=WEEK, delivery_day=DAY, bread=bread_z
        )
        AvailableBreadsForDeliveryDayFactory.create(
            year=YEAR, delivery_week=WEEK, delivery_day=DAY, bread=bread_a
        )

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [b["name"] for b in response.data["breads"]]
        self.assertEqual(names, ["Anisbrot", "Zopf"])

    def test_get_inactiveBreadExcluded(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        bread_active = BreadFactory.create(name="Roggenbrot", is_active=True)
        bread_inactive = BreadFactory.create(name="Altbrot", is_active=False)

        AvailableBreadsForDeliveryDayFactory.create(
            year=YEAR, delivery_week=WEEK, delivery_day=DAY, bread=bread_active
        )
        AvailableBreadsForDeliveryDayFactory.create(
            year=YEAR, delivery_week=WEEK, delivery_day=DAY, bread=bread_inactive
        )

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["breads"]), 1)
        self.assertEqual(response.data["breads"][0]["name"], "Roggenbrot")

    def test_get_differentWeekExcluded(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        bread = BreadFactory.create(name="Roggenbrot", is_active=True)
        AvailableBreadsForDeliveryDayFactory.create(
            year=YEAR, delivery_week=WEEK + 1, delivery_day=DAY, bread=bread
        )

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["breads"], [])

    def test_get_missingParams_returnsBadRequest(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(self.url, {"year": YEAR})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_unauthenticated_returns401or403(self):
        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertIn(
            response.status_code,
            [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN],
        )


class TestAvailableBreadsForDeliveryListViewPost(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    # Far enough ahead that the day is not over: the plan of a day that is
    # over cannot be changed.
    FUTURE_YEAR = 2099

    def setUp(self):
        super().setUp()
        self.url = reverse("bakery:breads-for-delivery-list")

    def test_post_activateBread_createsEntry(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        bread = BreadFactory.create(name="Roggenbrot")

        response = self.client.post(
            self.url,
            {
                "year": self.FUTURE_YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "bread_id": str(bread.id),
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertTrue(response.data["created"])
        self.assertTrue(
            AvailableBreadsForDeliveryDay.objects.filter(
                year=self.FUTURE_YEAR,
                delivery_week=WEEK,
                delivery_day=DAY,
                bread=bread,
            ).exists()
        )

    def test_post_activateBreadTwice_notCreatedAgain(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        bread = BreadFactory.create(name="Roggenbrot")
        AvailableBreadsForDeliveryDayFactory.create(
            year=self.FUTURE_YEAR, delivery_week=WEEK, delivery_day=DAY, bread=bread
        )

        response = self.client.post(
            self.url,
            {
                "year": self.FUTURE_YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "bread_id": str(bread.id),
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertFalse(response.data["created"])

    def test_post_deactivateBread_deletesEntry(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        bread = BreadFactory.create(name="Roggenbrot")
        AvailableBreadsForDeliveryDayFactory.create(
            year=self.FUTURE_YEAR, delivery_week=WEEK, delivery_day=DAY, bread=bread
        )

        response = self.client.post(
            self.url,
            {
                "year": self.FUTURE_YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "bread_id": str(bread.id),
                "is_active": False,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertTrue(response.data["deleted"])
        self.assertFalse(
            AvailableBreadsForDeliveryDay.objects.filter(
                year=self.FUTURE_YEAR,
                delivery_week=WEEK,
                delivery_day=DAY,
                bread=bread,
            ).exists()
        )

    def test_post_deactivateNonexistent_deletedFalse(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        bread = BreadFactory.create(name="Roggenbrot")

        response = self.client.post(
            self.url,
            {
                "year": self.FUTURE_YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "bread_id": str(bread.id),
                "is_active": False,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["deleted"])

    def _deactivate(self, bread, year, week):
        return self.client.post(
            self.url,
            {
                "year": year,
                "delivery_week": week,
                "delivery_day": DAY,
                "bread_id": str(bread.id),
                "is_active": False,
            },
        )

    def test_post_deactivateBread_clearsTheChoicesOfThatDayOnly(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        year, week = (
            datetime.date.today() + datetime.timedelta(weeks=4)
        ).isocalendar()[:2]
        bread = BreadFactory.create(name="Roggenbrot")
        AvailableBreadsForDeliveryDayFactory.create(
            year=year, delivery_week=week, delivery_day=DAY, bread=bread
        )
        that_day = BreadDeliveryFactory.create(
            year=year,
            delivery_week=week,
            pickup_location=create_pickup_location_with_opening_times([DAY]),
            bread=bread,
        )
        other_day = BreadDeliveryFactory.create(
            year=year,
            delivery_week=week,
            pickup_location=create_pickup_location_with_opening_times([DAY + 1]),
            bread=bread,
        )

        response = self._deactivate(bread, year, week)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["cleared_choices"], 1)
        that_day.refresh_from_db()
        other_day.refresh_from_db()
        self.assertIsNone(that_day.bread_id)
        self.assertEqual(other_day.bread_id, bread.id)

    def test_post_dryRun_countsTheChoicesAndChangesNothing(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        year, week = (
            datetime.date.today() + datetime.timedelta(weeks=4)
        ).isocalendar()[:2]
        bread = BreadFactory.create(name="Roggenbrot")
        AvailableBreadsForDeliveryDayFactory.create(
            year=year, delivery_week=week, delivery_day=DAY, bread=bread
        )
        delivery = BreadDeliveryFactory.create(
            year=year,
            delivery_week=week,
            pickup_location=create_pickup_location_with_opening_times([DAY]),
            bread=bread,
        )

        response = self.client.post(
            self.url,
            {
                "year": year,
                "delivery_week": week,
                "delivery_day": DAY,
                "bread_id": str(bread.id),
                "is_active": False,
                "dry_run": True,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["cleared_choices"], 1)
        self.assertTrue(
            AvailableBreadsForDeliveryDay.objects.filter(
                year=year, delivery_week=week, delivery_day=DAY, bread=bread
            ).exists()
        )
        delivery.refresh_from_db()
        self.assertEqual(delivery.bread_id, bread.id)

    def test_post_dayThatIsOver_isRejectedAndChangesNothing(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        bread = BreadFactory.create(name="Roggenbrot")
        AvailableBreadsForDeliveryDayFactory.create(
            year=2020, delivery_week=7, delivery_day=DAY, bread=bread
        )
        delivery = BreadDeliveryFactory.create(
            year=2020,
            delivery_week=7,
            pickup_location=create_pickup_location_with_opening_times([DAY]),
            bread=bread,
        )

        response = self._deactivate(bread, 2020, 7)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(
            AvailableBreadsForDeliveryDay.objects.filter(bread=bread).exists()
        )
        delivery.refresh_from_db()
        self.assertEqual(delivery.bread_id, bread.id)

    def test_post_nonexistentBread_returns404(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "bread_id": "00000000-0000-0000-0000-000000000000",
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_post_weekNotInTheYear_returns400AndKeepsTheEntry(self):
        # 2027 has 52 ISO weeks.
        self.client.force_login(MemberFactory.create(is_superuser=True))
        bread = BreadFactory.create(name="Roggenbrot")
        AvailableBreadsForDeliveryDayFactory.create(
            year=2027, delivery_week=52, delivery_day=DAY, bread=bread
        )

        response = self.client.post(
            self.url,
            {
                "year": 2027,
                "delivery_week": 53,
                "delivery_day": DAY,
                "bread_id": str(bread.id),
                "is_active": False,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(
            AvailableBreadsForDeliveryDay.objects.filter(bread=bread).exists()
        )


class TestPickupListView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.url = reverse("bakery:pickup-list")

    def test_get_noDeliveries_returnsEmptyEntries(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        pl = PickupLocationFactory.create()

        response = self.client.get(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "pickup_location_id": str(pl.id),
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["lists"][0]["entries"], [])

    def test_get_withDeliveries_returnsEntries(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        pl = PickupLocationFactory.create()
        bread = BreadFactory.create(name="Roggenbrot")
        member = MemberFactory.create()
        sub = BreadSubscriptionFactory.create(member=member)

        BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            subscription=sub,
            pickup_location=pl,
            bread=bread,
        )

        response = self.client.get(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "pickup_location_id": str(pl.id),
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        pickup_list = response.data["lists"][0]
        self.assertEqual(pickup_list["pickup_location_id"], str(pl.id))
        self.assertEqual(len(pickup_list["entries"]), 1)
        self.assertIn("Roggenbrot", pickup_list["bread_names"])

    def test_get_severalStationsInOneRequest_returnsOneListEach(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        first = PickupLocationFactory.create()
        second = PickupLocationFactory.create()

        response = self.client.get(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "pickup_location_ids[]": [str(first.id), str(second.id)],
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [entry["pickup_location_id"] for entry in response.data["lists"]],
            [str(first.id), str(second.id)],
        )

    def test_get_withoutAnyStation_returns400(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            self.url, {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_unauthenticated_returns401or403(self):
        response = self.client.get(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "pickup_location_id": "some-id",
            },
        )

        self.assertIn(
            response.status_code,
            [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN],
        )


@process_local_cache
class TestSolverPreviewView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, datetime.datetime(2026, 3, 9, 12))
        self.url = reverse("bakery:solver-preview")

    @patch("tapir.bakery.solver.collect_solver_input")
    def test_post_dayAfterTheDelivery_returns400(self, mock_collect_solver_input):
        mock_timezone(self, datetime.datetime(2026, 3, 13, 12))
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        mock_collect_solver_input.assert_not_called()

    @patch("tapir.bakery.solver.collect_solver_input")
    def test_post_onTheDeliveryDay_stillCalculates(self, mock_collect_solver_input):
        mock_timezone(self, datetime.datetime(2026, 3, 12, 12))
        self.client.force_login(MemberFactory.create(is_superuser=True))
        mock_collect_solver_input.return_value = None

        self.client.post(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
            format="json",
        )

        mock_collect_solver_input.assert_called_once_with(YEAR, WEEK, DAY)

    @patch("tapir.bakery.solver.solve_bread_planning_all")
    @patch("tapir.bakery.solver.collect_solver_input")
    def test_post_noData_returns422(self, mock_collect, mock_solve):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        mock_collect.return_value = None

        response = self.client.post(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)

    @patch("tapir.bakery.solver.solve_bread_planning_all")
    @patch("tapir.bakery.solver.collect_solver_input")
    def test_post_noSolution_returns422(self, mock_collect, mock_solve):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        cache_key = _solver_cache_key(YEAR, WEEK, DAY)
        cache.set(cache_key, {"solutions": [{}], "input_fingerprint": ""})
        mock_collect.return_value = {
            "breads": [],
            "locations": [],
            "deliveries": [],
        }
        mock_solve.return_value = {"solutions": [], "diagnostics": []}

        response = self.client.post(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)
        # The plan of an earlier run can no longer be applied.
        self.assertIsNone(cache.get(cache_key))

    @patch("tapir.bakery.solver.solve_bread_planning_all")
    @patch("tapir.bakery.solver.collect_solver_input")
    def test_post_withSolutions_returnsSummaries(self, mock_collect, mock_solve):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        bread = BreadFactory.create(name="Roggenbrot")

        mock_collect.return_value = {
            "available_breads": [bread],
            "pickup_locations": [],
            "stove_layers": 4,
        }
        mock_solve.return_value = {
            "solutions": [
                {
                    "bread_quantities": {bread.id: 10},
                    "remaining_quantities": {bread.id: 2},
                    "stove_sessions": [[[(bread.id, 10)]]],
                    "distribution": {},
                    "members_satisfied": 7,
                    "members_with_preferences": 9,
                    "deviation": 4,
                }
            ],
            "diagnostics": [],
        }

        response = self.client.post(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_solutions"], 1)
        self.assertEqual(len(response.data["solutions"]), 1)

        self.assertEqual(
            cache.get(_solver_cache_key(YEAR, WEEK, DAY))["preview_id"],
            response.data["preview_id"],
        )

        solution = response.data["solutions"][0]
        self.assertEqual(solution["index"], 0)
        self.assertEqual(solution["total_baked"], 10)
        self.assertEqual(solution["total_remaining"], 2)

    def test_post_unauthenticated_returns401or403(self):
        response = self.client.post(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
            format="json",
        )

        self.assertIn(
            response.status_code,
            [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN],
        )


@process_local_cache
class TestSolverPreviewDetailView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, datetime.datetime(2026, 3, 9, 12))
        self.url = reverse("bakery:solver-preview-detail")

    def test_get_noCache_returns404(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        cache.delete(_solver_cache_key(YEAR, WEEK, DAY))

        response = self.client.get(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "preview_id": "run",
                "solution_index": 0,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_get_withCache_returnsDetail(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        bread = BreadFactory.create(name="Roggenbrot")
        pl = PickupLocationFactory.create(name="Hofladen")

        cache_key = _solver_cache_key(YEAR, WEEK, DAY)
        cache.set(
            cache_key,
            {
                "solutions": [
                    {
                        "bread_quantities": {bread.id: 10},
                        "remaining_quantities": {bread.id: 2},
                        "stove_sessions": [[[(bread.id, 10)]]],
                        "distribution": {(bread.id, pl.id): 8},
                    }
                ],
                "preview_id": "run",
                "input_fingerprint": "",
            },
            timeout=3600,
        )

        response = self.client.get(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "preview_id": "run",
                "solution_index": 0,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["solution_index"], 0)
        self.assertEqual(response.data["total_solutions"], 1)
        self.assertTrue(len(response.data["quantities"]) > 0)
        self.assertTrue(len(response.data["stove_sessions"]) > 0)
        self.assertTrue(len(response.data["distribution"]) > 0)

    def test_get_sharedLayer_listsEveryBreadUnderTheLayersNumber(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        hell = BreadFactory.create(name="Dinkel hell")
        saaten = BreadFactory.create(name="Dinkel Saaten")

        cache.set(
            _solver_cache_key(YEAR, WEEK, DAY),
            {
                "solutions": [
                    {
                        "bread_quantities": {hell.id: 6, saaten.id: 6},
                        "remaining_quantities": {hell.id: 0, saaten.id: 0},
                        "stove_sessions": [[[(hell.id, 6), (saaten.id, 6)], []]],
                        "distribution": {},
                    }
                ],
                "preview_id": "run",
                "input_fingerprint": "",
            },
            timeout=3600,
        )

        response = self.client.get(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "preview_id": "run",
                "solution_index": 0,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [
                (layer["layer"], layer["bread_name"], layer["quantity"])
                for layer in response.data["stove_sessions"][0]["layers"]
            ],
            [(1, "Dinkel hell", 6), (1, "Dinkel Saaten", 6), (2, None, 0)],
        )

    def test_get_indexOutOfRange_returns404(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        bread = BreadFactory.create(name="Roggenbrot")

        cache_key = _solver_cache_key(YEAR, WEEK, DAY)
        cache.set(
            cache_key,
            {
                "solutions": [
                    {
                        "bread_quantities": {bread.id: 5},
                        "remaining_quantities": {bread.id: 1},
                        "stove_sessions": [],
                        "distribution": {},
                    }
                ],
                "preview_id": "run",
                "input_fingerprint": "",
            },
            timeout=3600,
        )

        response = self.client.get(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "preview_id": "run",
                "solution_index": 99,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_get_dayCalculatedAgainSinceThePreview_returns404(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        cache.set(
            _solver_cache_key(YEAR, WEEK, DAY),
            {"preview_id": "newer run", "solutions": [{}], "input_fingerprint": ""},
        )

        response = self.client.get(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "preview_id": "run",
                "solution_index": 0,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn("inzwischen neu berechnet", response.data["error"])


@process_local_cache
class TestSolverApplyView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, datetime.datetime(2026, 3, 9, 12))
        self.url = reverse("bakery:solver-apply")

    def test_post_noCache_returns404(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        cache.delete(_solver_cache_key(YEAR, WEEK, DAY))

        response = self.client.post(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "preview_id": "run",
                "solution_index": 0,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def _apply(self, preview_id="run", solution_index=0):
        return self.client.post(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "preview_id": preview_id,
                "solution_index": solution_index,
            },
            format="json",
        )

    @patch("tapir.bakery.solver.save_solution_to_db")
    def test_post_dayCalculatedAgainSinceThePreview_returns404AndSavesNothing(
        self, mock_save_solution_to_db
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        cache.set(
            _solver_cache_key(YEAR, WEEK, DAY),
            {"preview_id": "newer run", "solutions": [{}], "input_fingerprint": ""},
        )

        response = self._apply()

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        mock_save_solution_to_db.assert_not_called()

    @patch("tapir.bakery.solver.save_solution_to_db")
    def test_post_solutionDoesNotExist_returns404AndSavesNothing(
        self, mock_save_solution_to_db
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        cache.set(
            _solver_cache_key(YEAR, WEEK, DAY),
            {"preview_id": "run", "solutions": [{}], "input_fingerprint": ""},
        )

        response = self._apply(solution_index=1)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        mock_save_solution_to_db.assert_not_called()

    @patch("tapir.bakery.solver.save_solution_to_db")
    def test_post_dayAfterTheDelivery_returns400AndSavesNothing(
        self, mock_save_solution_to_db
    ):
        # The delivery is on Thursday, 2026-03-12.
        mock_timezone(self, datetime.datetime(2026, 3, 13, 12))
        self.client.force_login(MemberFactory.create(is_superuser=True))
        cache.set(
            _solver_cache_key(YEAR, WEEK, DAY),
            {"preview_id": "run", "solutions": [{}], "input_fingerprint": ""},
        )

        response = self._apply()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        mock_save_solution_to_db.assert_not_called()

    @staticmethod
    def _solver_input(direct_orders):
        location = PickupLocationInfo(
            location_id="hof",
            name="Hof",
            total_deliveries=8,
            fixed_demand={"roggen": direct_orders},
        )
        return {
            "available_breads": [],
            "pickup_locations": [location],
            "stove_layers": 4,
        }

    @patch("tapir.bakery.solver.save_solution_to_db")
    @patch("tapir.bakery.solver.collect_solver_input")
    def test_post_directOrderSinceThePreview_returns404AndSavesNothing(
        self, mock_collect_solver_input, mock_save_solution_to_db
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        cache.set(
            _solver_cache_key(YEAR, WEEK, DAY),
            {
                "solutions": [{}],
                "preview_id": "run",
                "input_fingerprint": solver_input_fingerprint(
                    self._solver_input(direct_orders=2)
                ),
            },
        )
        mock_collect_solver_input.return_value = self._solver_input(direct_orders=3)

        response = self.client.post(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "preview_id": "run",
                "solution_index": 0,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn("neu berechnen", response.data["error"])
        mock_save_solution_to_db.assert_not_called()

    @patch("tapir.bakery.solver.save_solution_to_db")
    @patch("tapir.bakery.solver.collect_solver_input")
    def test_post_withCache_appliesSolution(self, mock_collect_solver_input, mock_save):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        mock_collect_solver_input.return_value = self._solver_input(direct_orders=2)

        bread = BreadFactory.create(name="Roggenbrot")

        cached_results = [
            {
                "bread_quantities": {bread.id: 10},
                "remaining_quantities": {bread.id: 2},
                "stove_sessions": [],
                "distribution": {},
            }
        ]
        cache_key = _solver_cache_key(YEAR, WEEK, DAY)
        cache.set(
            cache_key,
            {
                "solutions": cached_results,
                "preview_id": "run",
                "input_fingerprint": solver_input_fingerprint(
                    self._solver_input(direct_orders=2)
                ),
            },
            timeout=3600,
        )

        response = self.client.post(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "preview_id": "run",
                "solution_index": 0,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["solution_index"], 0)
        mock_save.assert_called_once_with(YEAR, WEEK, DAY, cached_results[0])

    def test_post_unauthenticated_returns401or403(self):
        response = self.client.post(
            self.url,
            {
                "year": YEAR,
                "delivery_week": WEEK,
                "delivery_day": DAY,
                "preview_id": "run",
                "solution_index": 0,
            },
            format="json",
        )

        self.assertIn(
            response.status_code,
            [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN],
        )


class TestPreferenceSatisfactionMetricsView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.url = reverse("bakery:metrics-preference-satisfaction")

    def test_get_noDeliveries_returnsEmptyLocations(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["locations"], [])

    def test_get_withDeliveriesAndSolverResults_returnsMetrics(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        pl = create_pickup_location_with_opening_times([DAY], name="Hofladen")
        bread = BreadFactory.create(name="Roggenbrot")
        member = MemberFactory.create()
        sub = BreadSubscriptionFactory.create(member=member)

        BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            subscription=sub,
            pickup_location=pl,
            bread=bread,
        )

        BreadsPerPickupLocationPerWeekFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            pickup_location=pl,
            bread=bread,
            count=5,
        )

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["locations"]), 1)

        loc = response.data["locations"][0]
        self.assertEqual(loc["pickup_location_name"], "Hofladen")
        self.assertEqual(loc["total_deliveries"], 1)
        self.assertEqual(loc["directly_chosen"], 1)

    def test_get_memberWithNoFavorites_countedAsSatisfied(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        pl = create_pickup_location_with_opening_times([DAY], name="Hofladen")
        bread = BreadFactory.create(name="Roggenbrot")
        member = MemberFactory.create()
        sub = BreadSubscriptionFactory.create(member=member)

        BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            subscription=sub,
            pickup_location=pl,
            bread=None,
        )

        BreadsPerPickupLocationPerWeekFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            pickup_location=pl,
            bread=bread,
            count=5,
        )

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        loc = response.data["locations"][0]
        self.assertEqual(loc["no_favorites"], 1)
        self.assertEqual(loc["satisfied"], 1)

    def test_get_memberWithFavoriteAvailable_gotFavorite(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        pl = create_pickup_location_with_opening_times([DAY], name="Hofladen")
        bread = BreadFactory.create(name="Roggenbrot")
        member = MemberFactory.create()
        sub = BreadSubscriptionFactory.create(member=member)

        BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            subscription=sub,
            pickup_location=pl,
            bread=None,
        )

        BreadsPerPickupLocationPerWeekFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            pickup_location=pl,
            bread=bread,
            count=5,
        )

        pref = PreferredBread.objects.create(member=member)
        pref.breads.add(bread)

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        loc = response.data["locations"][0]
        self.assertEqual(loc["got_favorite"], 1)
        self.assertEqual(loc["satisfied"], 1)

    def test_get_memberWithFavoriteNotAvailable_noMatch(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        pl = create_pickup_location_with_opening_times([DAY], name="Hofladen")
        bread_available = BreadFactory.create(name="Roggenbrot")
        bread_wanted = BreadFactory.create(name="Dinkelkruste")
        member = MemberFactory.create()
        sub = BreadSubscriptionFactory.create(member=member)

        BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            subscription=sub,
            pickup_location=pl,
            bread=None,
        )

        BreadsPerPickupLocationPerWeekFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            pickup_location=pl,
            bread=bread_available,
            count=0,
        )

        pref = PreferredBread.objects.create(member=member)
        pref.breads.add(bread_wanted)

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        loc = response.data["locations"][0]
        self.assertEqual(loc["no_match"], 1)

    def test_get_locationsSortedAlphabetically(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        pl_z = create_pickup_location_with_opening_times([DAY], name="Zentrallager")
        pl_a = create_pickup_location_with_opening_times([DAY], name="Abholpunkt")
        bread = BreadFactory.create(name="Roggenbrot")

        for pickup_location in [pl_z, pl_a]:
            # A member belongs to one station per week, so the second station
            # needs its own member.
            BreadDeliveryFactory.create(
                year=YEAR,
                delivery_week=WEEK,
                subscription=BreadSubscriptionFactory.create(
                    member=MemberFactory.create()
                ),
                pickup_location=pickup_location,
                bread=bread,
            )
            BreadsPerPickupLocationPerWeekFactory.create(
                year=YEAR,
                delivery_week=WEEK,
                pickup_location=pickup_location,
                bread=bread,
                count=1,
            )

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [loc["pickup_location_name"] for loc in response.data["locations"]]
        self.assertEqual(names, ["Abholpunkt", "Zentrallager"])

    def test_get_unauthenticated_returns401or403(self):
        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK},
        )

        self.assertIn(
            response.status_code,
            [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN],
        )


class TestPreferredBreadStatisticsView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.url = reverse("bakery:preferred-bread-statistics")

    def test_get_noDeliveries_returnsZeros(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_members"], 0)
        self.assertEqual(response.data["breads"], [])

    def test_get_membersWithPreferences_returnsCounts(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        pl = create_pickup_location_with_opening_times([DAY])
        bread_a = BreadFactory.create(name="Anisbrot")
        bread_r = BreadFactory.create(name="Roggenbrot")

        member1 = MemberFactory.create()
        member2 = MemberFactory.create()
        sub1 = BreadSubscriptionFactory.create(member=member1)
        sub2 = BreadSubscriptionFactory.create(member=member2)

        BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            subscription=sub1,
            pickup_location=pl,
            bread=None,
        )
        BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            subscription=sub2,
            pickup_location=pl,
            bread=None,
        )

        pref1 = PreferredBread.objects.create(member=member1)
        pref1.breads.add(bread_a, bread_r)

        pref2 = PreferredBread.objects.create(member=member2)
        pref2.breads.add(bread_r)

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_members"], 2)
        self.assertEqual(response.data["members_with_preferences"], 2)
        self.assertEqual(response.data["members_without_preferences"], 0)

        bread_map = {b["bread_name"]: b["count"] for b in response.data["breads"]}
        self.assertEqual(bread_map["Roggenbrot"], 2)
        self.assertEqual(bread_map["Anisbrot"], 1)

    def test_get_memberWithoutPreferences_countedAsWithout(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        pl = create_pickup_location_with_opening_times([DAY])
        member = MemberFactory.create()
        sub = BreadSubscriptionFactory.create(member=member)

        BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            subscription=sub,
            pickup_location=pl,
            bread=None,
        )

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_members"], 1)
        self.assertEqual(response.data["members_without_preferences"], 1)

    def test_get_sortedByCountDescending(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        pl = create_pickup_location_with_opening_times([DAY])
        bread_a = BreadFactory.create(name="Anisbrot")
        bread_r = BreadFactory.create(name="Roggenbrot")

        for _ in range(3):
            m = MemberFactory.create()
            s = BreadSubscriptionFactory.create(member=m)
            BreadDeliveryFactory.create(
                year=YEAR,
                delivery_week=WEEK,
                subscription=s,
                pickup_location=pl,
                bread=None,
            )
            pref = PreferredBread.objects.create(member=m)
            pref.breads.add(bread_r)

        m = MemberFactory.create()
        s = BreadSubscriptionFactory.create(member=m)
        BreadDeliveryFactory.create(
            year=YEAR,
            delivery_week=WEEK,
            subscription=s,
            pickup_location=pl,
            bread=None,
        )
        pref = PreferredBread.objects.create(member=m)
        pref.breads.add(bread_a)

        response = self.client.get(
            self.url,
            {"year": YEAR, "delivery_week": WEEK, "delivery_day": DAY},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [b["bread_name"] for b in response.data["breads"]]
        self.assertEqual(names, ["Roggenbrot", "Anisbrot"])

    def test_get_plainMember_isRejected(self):
        self.client.force_login(MemberFactory.create())

        response = self.client.get(self.url, {"year": YEAR, "delivery_week": WEEK})

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class TestBakeryEndpointsRequireCoopManage(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.client.force_login(MemberFactory.create())

    def test_pickupList_plainMember_isForbidden(self):
        response = self.client.get(
            reverse("bakery:pickup-list"),
            {"year": YEAR, "week": WEEK, "pickup_location_id": "whatever"},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_preferenceSatisfactionMetrics_plainMember_isForbidden(self):
        response = self.client.get(
            reverse("bakery:metrics-preference-satisfaction"),
            {"year": YEAR, "delivery_week": WEEK},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reportsPage_plainMember_isForbidden(self):
        response = self.client.get(reverse("bakery:reports"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_weeklyPlanPage_plainMember_isForbidden(self):
        response = self.client.get(reverse("bakery:weekly-plan-breads"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ingredientsLabelsPage_plainMember_isForbidden(self):
        response = self.client.get(reverse("bakery:ingredients-labels-breads"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    @override_settings(BAKERY_ENABLED=True)
    def test_chooseBreadsPage_ownMemberId_isAllowed(self):

        response = self.client.get(reverse("bakery:choose-breads"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    @override_settings(BAKERY_ENABLED=True)
    def test_chooseBreadsPage_foreignMemberId_isForbidden(self):
        victim = MemberFactory.create()

        response = self.client.get(
            reverse("bakery:choose-breads"), {"member_id": str(victim.id)}
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    @override_settings(BAKERY_ENABLED=False)
    def test_adminPages_bakeryDisabled_areNotFound(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        for name in ("reports", "weekly-plan-breads", "ingredients-labels-breads"):
            with self.subTest(page=name):
                response = self.client.get(reverse(f"bakery:{name}"))
                self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    @override_settings(BAKERY_ENABLED=False)
    def test_adminPages_bakeryDisabled_plainMemberStillGets403(self):
        for name in ("reports", "weekly-plan-breads", "ingredients-labels-breads"):
            with self.subTest(page=name):
                response = self.client.get(reverse(f"bakery:{name}"))
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    @override_settings(BAKERY_ENABLED=True)
    def test_chooseBreadsPage_anonymous_isRedirectedToLogin(self):
        self.client.logout()

        response = self.client.get(reverse("bakery:choose-breads"))

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)

    @override_settings(BAKERY_ENABLED=False)
    def test_chooseBreadsPage_bakeryDisabled_isNotFound(self):
        response = self.client.get(reverse("bakery:choose-breads"))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    @override_settings(BAKERY_ENABLED=True)
    def test_adminPages_coopManager_isAllowed(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        for name in ("reports", "weekly-plan-breads", "ingredients-labels-breads"):
            with self.subTest(page=name):
                response = self.client.get(reverse(f"bakery:{name}"))
                self.assertEqual(response.status_code, status.HTTP_200_OK)


class TestSolverUnavailable(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.client.force_login(MemberFactory.create(is_superuser=True))

    @patch("tapir.bakery.views.is_solver_available", return_value=False)
    def test_solverPreview_withoutOrtools_returns503(self, _mock):
        response = self.client.post(
            reverse("bakery:solver-preview"),
            {"year": YEAR, "delivery_week": WEEK},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn("ortools", response.data["error"])

    @patch("tapir.bakery.views.is_solver_available", return_value=False)
    def test_solverApply_withoutOrtools_returns503(self, _mock):
        response = self.client.post(
            reverse("bakery:solver-apply"),
            {"year": YEAR, "delivery_week": WEEK},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn("ortools", response.data["error"])

    def test_isSolverAvailable_missingPackage_isFalse(self):
        from tapir.bakery import solver_availability

        with patch.object(solver_availability, "find_spec", return_value=None):
            self.assertFalse(solver_availability.is_solver_available())

    def test_isSolverAvailable_finderRaises_isFalse(self):
        from tapir.bakery import solver_availability

        with patch.object(
            solver_availability, "find_spec", side_effect=ImportError("gone")
        ):
            self.assertFalse(solver_availability.is_solver_available())

    def test_isSolverAvailable_inThisEnvironment_isTrue(self):
        # The dev image installs --extras bakery.
        from tapir.bakery.solver_availability import is_solver_available

        self.assertTrue(is_solver_available())
