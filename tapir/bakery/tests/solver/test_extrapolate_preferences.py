from collections import Counter

from django.test import SimpleTestCase

from tapir.bakery.solver.preferences import extrapolate_preferences

LOCATION = "Markt"


def given(member_id, *bread_ids):
    return {
        "member_id": member_id,
        "location_id": LOCATION,
        "preferred_bread_ids": list(bread_ids),
        "extrapolated": False,
    }


class TestExtrapolatePreferences(SimpleTestCase):
    def _extrapolate(self, preferences, member_ids, threshold_percent=33):
        return extrapolate_preferences(
            preferences,
            {LOCATION: Counter(member_ids)},
            available_bread_ids={"Roggen", "Dinkel", "Kürbis"},
            threshold_percent=threshold_percent,
        )

    def test_extrapolatePreferences_default_assumesFavouritesInTheRatioOfTheGivenOnes(
        self,
    ):
        preferences = [
            given("m1", "Roggen"),
            given("m2", "Roggen"),
            given("m3", "Dinkel"),
        ]

        result = self._extrapolate(preferences, ["m1", "m2", "m3", "m4", "m5", "m6"])

        self.assertEqual(
            Counter(entry["preferred_bread_ids"][0] for entry in result),
            Counter({"Roggen": 2, "Dinkel": 1}),
        )
        self.assertEqual({entry["member_id"] for entry in result}, {"m4", "m5", "m6"})
        self.assertTrue(all(entry["extrapolated"] for entry in result))

    def test_extrapolatePreferences_memberWithSeveralFavourites_countsEachInPart(
        self,
    ):
        preferences = [given("m1", "Roggen", "Dinkel"), given("m2", "Roggen")]

        result = self._extrapolate(preferences, ["m1", "m2", "m3", "m4", "m5", "m6"])

        # Roggen 1.5, Dinkel 0.5: 3 and 1 of the 4 members without favourites.
        self.assertEqual(
            Counter(entry["preferred_bread_ids"][0] for entry in result),
            Counter({"Roggen": 3, "Dinkel": 1}),
        )

    def test_extrapolatePreferences_memberWithTwoOpenSlots_assumesAFavouriteForEach(
        self,
    ):
        result = self._extrapolate([given("m1", "Roggen")], ["m1", "m2", "m2"])

        self.assertEqual([entry["member_id"] for entry in result], ["m2", "m2"])

    def test_extrapolatePreferences_shareBelowTheThreshold_assumesNothing(self):
        preferences = [given("m1", "Roggen")]

        result = self._extrapolate(
            preferences, ["m1", "m2", "m3", "m4"], threshold_percent=33
        )

        self.assertEqual(result, [])

    def test_extrapolatePreferences_shareAtTheThreshold_assumesFavourites(self):
        preferences = [given("m1", "Roggen")]

        result = self._extrapolate(preferences, ["m1", "m2"], threshold_percent=50)

        self.assertEqual(
            [(entry["member_id"], entry["preferred_bread_ids"]) for entry in result],
            [("m2", ["Roggen"])],
        )

    def test_extrapolatePreferences_favouritesNotBakedThatDay_areLeftOut(self):
        preferences = [given("m1", "Roggen", "Baguette"), given("m2", "Baguette")]

        result = self._extrapolate(preferences, ["m1", "m2", "m3", "m4"])

        self.assertEqual(
            [entry["preferred_bread_ids"] for entry in result],
            [["Roggen"], ["Roggen"]],
        )
