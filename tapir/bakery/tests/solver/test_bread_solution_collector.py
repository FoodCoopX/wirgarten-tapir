from django.test import SimpleTestCase

from tapir.bakery.solver.collector import BreadSolutionCollector


class TestBreadSolutionCollector(SimpleTestCase):
    @staticmethod
    def _plan(objective, satisfied=100, baked=200, sessions=2):
        return {
            "_objective": objective,
            "members_satisfied": satisfied,
            "bread_quantities": {"rye": baked},
            "stove_sessions": [[[("rye", baked)]]] * sessions,
            "distribution": {("rye", "farm"): satisfied},
        }

    def _get_best(self, plans):
        collector = BreadSolutionCollector(max_solutions=10, extract_fn=None)
        collector.solutions.extend(plans)
        return collector.get_best_solutions()

    def test_getBestSolutions_slightlyFewerFavourites_offersThePlan(self):
        best = self._plan(-20_000_000)
        alternative = self._plan(-20_050_000, satisfied=95)

        self.assertEqual(self._get_best([alternative, best]), [best, alternative])

    def test_getBestSolutions_clearlyWorsePlans_offersOnlyTheBest(self):
        best = self._plan(-20_000_000)
        for name, worse in {
            "fewer favourites": self._plan(-20_060_000, satisfied=94),
            "more loaves": self._plan(-20_001_100, baked=211),
            "more sessions": self._plan(-20_900_000, sessions=3),
        }.items():
            with self.subTest(name):
                self.assertEqual(self._get_best([best, worse]), [best])

    def test_getBestSolutions_samePlanTwice_offersItOnce(self):
        best = self._plan(-20_000_000)

        self.assertEqual(self._get_best([best, self._plan(-20_000_000)]), [best])

    def test_getBestSolutions_sameLayersInAnotherOrder_offersThePlanOnce(self):
        best = self._plan(-20_000_000)
        best["stove_sessions"] = [[[("rye", 100)], [("spelt", 100)]]]
        same = self._plan(-20_000_000)
        same["stove_sessions"] = [[[("spelt", 100)], [("rye", 100)]]]

        self.assertEqual(self._get_best([best, same]), [best])
