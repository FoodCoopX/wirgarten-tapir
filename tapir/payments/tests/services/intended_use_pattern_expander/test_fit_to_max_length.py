from tapir.payments.services.intended_use_pattern_expander import (
    IntendedUsePatternExpander,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestFitToMaxLength(TapirUnitTest):
    def test_fitToMaxLength_exactlyMaxLength_returnedUnchanged(self):
        intended_use = "x" * 140

        self.assertEqual(
            intended_use, IntendedUsePatternExpander._fit_to_max_length(intended_use)
        )

    def test_fitToMaxLength_multipleLines_newlinesCountAsSingleSpace(self):
        intended_use = f"{"x" * 70}\n{"x" * 69}"

        self.assertEqual(
            intended_use, IntendedUsePatternExpander._fit_to_max_length(intended_use)
        )

    def test_fitToMaxLength_longerThanMaxLength_truncatedToMaxLength(self):
        self.assertEqual(
            "x" * 140, IntendedUsePatternExpander._fit_to_max_length("x" * 141)
        )

    def test_fitToMaxLength_specialCharactersExpandBeyondMaxLength_returnsSanitizedAndTruncated(
        self,
    ):
        self.assertEqual(
            "x" * 139 + "o",
            IntendedUsePatternExpander._fit_to_max_length("x" * 139 + "ö"),
        )

    def test_fitToMaxLength_truncationEndsOnSpace_trailingSpaceRemoved(self):
        self.assertEqual(
            "x" * 139,
            IntendedUsePatternExpander._fit_to_max_length("x" * 139 + " yy"),
        )
