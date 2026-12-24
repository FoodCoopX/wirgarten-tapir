from django.test import SimpleTestCase

from tapir.bakery.solver.dataclasses import PickupLocationInfo
from tapir.bakery.solver.django_integration import solver_input_fingerprint


def solver_input(locations, **other):
    return {
        "available_breads": [],
        "pickup_locations": [
            PickupLocationInfo(
                location_id=name,
                name=name,
                total_deliveries=total_deliveries,
                fixed_demand=direct_orders,
            )
            for name, total_deliveries, direct_orders in locations
        ],
        "stove_layers": 4,
        **other,
    }


class TestSolverInputFingerprint(SimpleTestCase):
    MARKT = ("Markt", 6, {"Roggen": 2, "Dinkel": 1})
    HOF = ("Hof", 3, {})

    def test_solverInputFingerprint_sameDataInAnotherOrder_staysTheSame(self):
        reordered = ("Markt", 6, {"Dinkel": 1, "Roggen": 2})

        self.assertEqual(
            solver_input_fingerprint(solver_input([self.MARKT, self.HOF])),
            solver_input_fingerprint(solver_input([self.HOF, reordered])),
        )

    def test_solverInputFingerprint_anotherDirectOrder_changes(self):
        changed = ("Markt", 6, {"Roggen": 3, "Dinkel": 1})

        self.assertNotEqual(
            solver_input_fingerprint(solver_input([self.MARKT])),
            solver_input_fingerprint(solver_input([changed])),
        )

    def test_solverInputFingerprint_otherFavouritesOrSettings_staysTheSame(self):
        self.assertEqual(
            solver_input_fingerprint(
                solver_input([self.MARKT], even_distribution_weight=0)
            ),
            solver_input_fingerprint(
                solver_input([self.MARKT], even_distribution_weight=100)
            ),
        )
