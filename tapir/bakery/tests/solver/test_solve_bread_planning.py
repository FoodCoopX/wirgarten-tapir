from dataclasses import replace
from unittest.mock import patch

from django.test import SimpleTestCase
from ortools.sat.python import cp_model

from tapir.bakery.solver.dataclasses import BreadInfo, PickupLocationInfo
from tapir.bakery.solver.solve import solve_bread_planning

ORIGINAL_SOLVE = cp_model.CpSolver.solve


def fixed_bread(bread_id, fixed_pieces):
    # A fixed amount needs no stove, which keeps these plans small.
    return BreadInfo(
        bread_id=bread_id,
        name=bread_id,
        pieces_per_stove_layer=[],
        can_span_sessions=False,
        min_pieces=None,
        max_pieces=None,
        min_remaining_pieces=0,
        fixed_pieces=fixed_pieces,
    )


def oven_bread(bread_id, pieces_per_layer=10, min_pieces=None, min_remaining=0):
    return BreadInfo(
        bread_id=bread_id,
        name=bread_id,
        pieces_per_stove_layer=[pieces_per_layer],
        can_span_sessions=False,
        min_pieces=min_pieces,
        max_pieces=None,
        min_remaining_pieces=min_remaining,
    )


def location(location_id, total_deliveries, direct_orders=None):
    return PickupLocationInfo(
        location_id=location_id,
        name=location_id,
        total_deliveries=total_deliveries,
        fixed_demand=direct_orders or {},
    )


def favourite(member_id, location_id, bread_id, extrapolated=False):
    return {
        "member_id": member_id,
        "location_id": location_id,
        "preferred_bread_ids": [bread_id],
        "extrapolated": extrapolated,
    }


class TestSolveBreadPlanning(SimpleTestCase):
    """
    The even distribution tests: 6 Roggen and 3 Dinkel for 6 deliveries at
    Markt and 3 at Hof, so the ratio of the totals is 2 : 1 everywhere, and
    all 6 members at Markt like Dinkel best.
    """

    def _solve(self, even_distribution_weight, member_preferences, breads, locations):
        return solve_bread_planning(
            available_breads=breads,
            pickup_locations=locations,
            capacities={
                (bread.bread_id, loc.location_id): loc.total_deliveries
                for bread in breads
                for loc in locations
            },
            time_limit_seconds=10,
            member_preferences=member_preferences,
            even_distribution_weight=even_distribution_weight,
        )

    def _solve_markt_and_hof(self, even_distribution_weight):
        result = self._solve(
            even_distribution_weight,
            [favourite(f"m{i}", "Markt", "Dinkel") for i in range(6)],
            [fixed_bread("Roggen", 6), fixed_bread("Dinkel", 3)],
            [location("Markt", 6), location("Hof", 3)],
        )
        self.assertIsNotNone(result.plan, result.diagnostics)
        return result.plan.distribution

    def test_solveBreadPlanning_evenDistributionWeight100_sharesInTheRatioOfTheTotals(
        self,
    ):
        distribution = self._solve_markt_and_hof(even_distribution_weight=100)

        self.assertEqual(distribution.get(("Roggen", "Markt")), 4)
        self.assertEqual(distribution.get(("Dinkel", "Markt")), 2)
        self.assertEqual(distribution.get(("Roggen", "Hof")), 2)
        self.assertEqual(distribution.get(("Dinkel", "Hof")), 1)

    def test_solveBreadPlanning_evenDistributionWeight0_followsTheFavourites(self):
        distribution = self._solve_markt_and_hof(even_distribution_weight=0)

        self.assertEqual(distribution.get(("Dinkel", "Markt")), 3)
        self.assertIsNone(distribution.get(("Dinkel", "Hof")))

    def test_solveBreadPlanning_extrapolatedFavourite_givesWayToAGivenOne(self):
        # One delivery, one loaf of each: a given favourite wins over an
        # assumed one, and only given ones count as satisfied members.
        result = self._solve(
            0,
            [
                favourite("given", "Markt", "Roggen"),
                favourite("assumed", "Markt", "Dinkel", extrapolated=True),
            ],
            [fixed_bread("Roggen", 1), fixed_bread("Dinkel", 1)],
            [location("Markt", 1)],
        )

        self.assertIsNotNone(result.plan, result.diagnostics)
        self.assertEqual(result.plan.distribution, {("Roggen", "Markt"): 1})

    def test_solveBreadPlanning_directOrdersOfAFavourite_membersGetLoavesOfTheirOwn(
        self,
    ):
        # At Markt 5 loaves of Roggen are ordered directly and 5 more members
        # like it best; nobody at Hof has a favourite.
        result = self._solve(
            0,
            [favourite(f"m{i}", "Markt", "Roggen") for i in range(5)],
            [fixed_bread("Roggen", 10), fixed_bread("Dinkel", 10)],
            [location("Markt", 10, {"Roggen": 5}), location("Hof", 10)],
        )

        self.assertIsNotNone(result.plan, result.diagnostics)
        self.assertEqual(result.plan.distribution.get(("Roggen", "Markt")), 10)

    def test_solveBreadPlanning_fewerDeliveriesThanOneLayerHolds_bakesOneLayer(self):
        result = self._solve(0, [], [oven_bread("Roggen")], [location("Markt", 2)])

        self.assertIsNotNone(result.plan, result.diagnostics)
        self.assertEqual(result.plan.bread_quantities, {"Roggen": 10})
        self.assertEqual(result.plan.remaining_quantities, {"Roggen": 8})

    def test_solveBreadPlanning_minimumFarAboveTheDeliveries_bakesTheMinimum(self):
        result = self._solve(
            0, [], [oven_bread("Roggen", min_pieces=30)], [location("Markt", 5)]
        )

        self.assertIsNotNone(result.plan, result.diagnostics)
        self.assertEqual(result.plan.bread_quantities, {"Roggen": 30})
        self.assertEqual(result.errors, [])

    def test_solveBreadPlanning_leftoversFarAboveTheDeliveries_bakesThem(self):
        result = self._solve(
            0, [], [oven_bread("Roggen", min_remaining=20)], [location("Markt", 5)]
        )

        self.assertIsNotNone(result.plan, result.diagnostics)
        self.assertEqual(result.plan.bread_quantities, {"Roggen": 30})

    def test_solveBreadPlanning_breadNobodyOrders_stillBakesItsLeftovers(self):
        result = self._solve(
            0,
            [],
            [oven_bread("Dinkel", min_remaining=4), oven_bread("Roggen")],
            [location("Markt", 20, {"Roggen": 20})],
        )

        self.assertIsNotNone(result.plan, result.diagnostics)
        self.assertGreaterEqual(result.plan.remaining_quantities["Dinkel"], 4)

    def test_solveBreadPlanning_maximumZeroForTheDay_needsNoLeftovers(self):
        not_today = replace(oven_bread("Dinkel", min_remaining=2), max_pieces=0)

        result = self._solve(
            0, [], [not_today, oven_bread("Roggen")], [location("Markt", 10)]
        )

        self.assertIsNotNone(result.plan, result.diagnostics)
        self.assertEqual(result.plan.bread_quantities["Dinkel"], 0)

    def test_solveBreadPlanning_fixedAmountZeroForTheDay_needsNoLeftovers(self):
        not_today = replace(fixed_bread("Dinkel", 0), min_remaining_pieces=2)

        result = self._solve(
            0, [], [not_today, oven_bread("Roggen")], [location("Markt", 10)]
        )

        self.assertIsNotNone(result.plan, result.diagnostics)
        self.assertEqual(result.plan.bread_quantities, {"Dinkel": 0, "Roggen": 10})

    def test_solveBreadPlanning_evenDistributionWeight100_bakesTheSameAsWithout(self):
        # 8 loaves of Dinkel cannot reach 20 pickup locations evenly, which is
        # no reason not to bake them for the 8 members who like them best.
        plans = {}
        for weight in (0, 100):
            result = self._solve(
                weight,
                [favourite(f"m{i}", f"Ort{i}", "Dinkel") for i in range(8)],
                [oven_bread("Dinkel", 8), oven_bread("Roggen", 31)],
                [location(f"Ort{i}", 5) for i in range(20)],
            )
            self.assertIsNotNone(result.plan, result.diagnostics)
            plans[weight] = result.plan

        self.assertEqual(plans[0].bread_quantities, {"Dinkel": 8, "Roggen": 93})
        self.assertEqual(plans[100].bread_quantities, plans[0].bread_quantities)

    @patch.object(cp_model.CpSolver, "solve", autospec=True)
    def test_solveBreadPlanning_timeLimitReached_saysThePlanMayNotBeTheBest(
        self, mock_solve
    ):
        def solve_without_proof(solver, model, callback=None):
            ORIGINAL_SOLVE(solver, model, callback)
            return cp_model.FEASIBLE

        mock_solve.side_effect = solve_without_proof

        result = self._solve(0, [], [oven_bread("Roggen")], [location("Markt", 10)])

        self.assertIsNotNone(result.plan)
        self.assertEqual(result.status, "feasible")
        self.assertIn("time_limit", [d.category for d in result.diagnostics])

    def test_solveBreadPlanning_severalBreadsInASession_groupsTheirLayers(self):
        result = solve_bread_planning(
            available_breads=[
                oven_bread("Dinkel", min_pieces=20),
                oven_bread("Roggen", min_pieces=20),
            ],
            pickup_locations=[location("Markt", 40)],
            capacities={("Dinkel", "Markt"): 40, ("Roggen", "Markt"): 40},
            time_limit_seconds=10,
        )

        (session,) = result.plan.stove_sessions
        names = [layer[0][0] for layer in session]
        self.assertEqual(names, sorted(names))
        self.assertEqual(len(names), 4)
