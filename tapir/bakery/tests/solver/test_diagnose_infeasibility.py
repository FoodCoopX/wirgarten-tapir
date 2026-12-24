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
    def _error_categories(self, breads, total_deliveries):
        diagnostics = diagnose_infeasibility(
            available_breads=breads,
            pickup_locations=[
                PickupLocationInfo(
                    location_id="Markt", name="Markt", total_deliveries=total_deliveries
                )
            ],
            capacities={(b.bread_id, "Markt"): total_deliveries for b in breads},
            max_sessions=10,
            stove_layers=4,
        )
        return [d.category for d in diagnostics if d.level == "error"]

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
