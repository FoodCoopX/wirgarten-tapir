from dataclasses import replace

from django.test import SimpleTestCase

from tapir.bakery.solver.dataclasses import BreadInfo, PickupLocationInfo
from tapir.bakery.solver.diagnostics import diagnose_infeasibility


def bread(bread_id, pieces_per_layer=10, fixed_pieces=None, min_remaining=0):
    return BreadInfo(
        bread_id=bread_id,
        name=bread_id,
        pieces_per_stove_layer=[pieces_per_layer],
        can_span_sessions=True,
        min_pieces=None,
        max_pieces=None,
        min_remaining_pieces=min_remaining,
        fixed_pieces=fixed_pieces,
    )


class TestDiagnoseInfeasibility(SimpleTestCase):
    def _diagnose(
        self, breads, total_deliveries, fixed_demand=None, chosen_bread_names=None
    ):
        return diagnose_infeasibility(
            available_breads=breads,
            pickup_locations=[
                PickupLocationInfo(
                    location_id="Markt",
                    name="Markt",
                    total_deliveries=total_deliveries,
                    fixed_demand=fixed_demand or {},
                    chosen_bread_names=chosen_bread_names or {},
                )
            ],
            capacities={(b.bread_id, "Markt"): total_deliveries for b in breads},
            max_sessions=10,
            stove_layers=4,
        )

    def _error_categories(self, breads, total_deliveries):
        return [
            d.category
            for d in self._diagnose(breads, total_deliveries)
            if d.level == "error"
        ]

    def test_diagnoseInfeasibility_deliveriesAboveTheWholeOven_reportsTheOven(self):
        # Each of the 8 breads reaches 112 loaves, but the oven holds 560.
        breads = [bread(f"Brot{i}", pieces_per_layer=14) for i in range(8)]

        self.assertEqual(
            self._error_categories(breads, total_deliveries=700),
            ["deliveries_exceed_oven"],
        )
        self.assertEqual(self._error_categories(breads, total_deliveries=560), [])

    def test_diagnoseInfeasibility_largeFixedAmount_takesNoRoomInTheOven(self):
        breads = [bread("Roggen", fixed_pieces=600), bread("Dinkel")]

        self.assertEqual(self._error_categories(breads, total_deliveries=605), [])

    def test_diagnoseInfeasibility_leftoversTakeTheLastRoomInTheOven_reportsTheOven(
        self,
    ):
        breads = [
            bread(f"Brot{i}", pieces_per_layer=14, min_remaining=2) for i in range(8)
        ]

        self.assertEqual(
            self._error_categories(breads, total_deliveries=560),
            ["deliveries_exceed_oven"],
        )
        self.assertEqual(self._error_categories(breads, total_deliveries=540), [])

    def test_diagnoseInfeasibility_fixedAmountBelowTheLeftovers_isReported(self):
        breads = [bread("Roggen", fixed_pieces=3, min_remaining=5), bread("Dinkel")]

        self.assertEqual(
            self._error_categories(breads, total_deliveries=10),
            ["amount_below_min_remaining"],
        )

    def test_diagnoseInfeasibility_noWholeLayersBetweenMinAndMax_namesTheNearestAmounts(
        self,
    ):
        roggen = replace(bread("Roggen"), min_pieces=12, max_pieces=18)

        errors = [
            d
            for d in self._diagnose([roggen, bread("Dinkel")], total_deliveries=10)
            if d.level == "error"
        ]

        self.assertEqual([d.category for d in errors], ["min_not_achievable"])
        self.assertIn("10 oder 20 Stück", errors[0].message)

    def test_diagnoseInfeasibility_unsplittableBreadsWithLargeLayers_reportsTheOven(
        self,
    ):
        # Only 8 of the 40 layers can hold 14 loaves: 8 × 14 + 32 × 10 = 432.
        breads = [
            replace(bread(f"Gross{i}", pieces_per_layer=14), can_span_sessions=False)
            for i in range(2)
        ] + [bread(f"Klein{i}") for i in range(6)]

        self.assertEqual(self._error_categories(breads, total_deliveries=432), [])
        self.assertEqual(
            self._error_categories(breads, total_deliveries=433),
            ["deliveries_exceed_oven"],
        )

    def test_diagnoseInfeasibility_maximumOfZero_doesNotWarn(self):
        roggen = replace(bread("Roggen"), max_pieces=0)

        self.assertEqual(
            self._diagnose([roggen, bread("Dinkel")], total_deliveries=10), []
        )

    def test_diagnoseInfeasibility_chosenBreadNotBaked_namesTheBread(self):
        diagnostics = self._diagnose(
            [bread("Dinkel")],
            total_deliveries=10,
            fixed_demand={"x1": 2},
            chosen_bread_names={"x1": "Walnuss"},
        )

        self.assertEqual(
            [d.category for d in diagnostics], ["fixed_demand_unavailable"]
        )
        self.assertIn("'Walnuss'", diagnostics[0].message)
