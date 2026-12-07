from tapir.payments.services.intended_use_pattern_expander import (
    IntendedUsePatternExpander,
)
from tapir.payments.types import ExpandedIntendedUse
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestFitToMaxLength(TapirUnitTest):
    def test_fitToMaxLength_exactlyMaxLength_returnedUnchanged(self):
        intended_use = "x" * 140

        self.assertEqual(
            ExpandedIntendedUse(text=intended_use, truncated=False),
            IntendedUsePatternExpander._fit_to_max_length(intended_use),
        )

    def test_fitToMaxLength_multipleLines_newlinesCountAsSingleSpace(self):
        intended_use = f"{"x" * 70}\n{"x" * 69}"

        self.assertEqual(
            ExpandedIntendedUse(text=intended_use, truncated=False),
            IntendedUsePatternExpander._fit_to_max_length(intended_use),
        )

    def test_fitToMaxLength_longerThanMaxLength_truncatedToMaxLength(self):
        self.assertEqual(
            ExpandedIntendedUse(text="x" * 140, truncated=True),
            IntendedUsePatternExpander._fit_to_max_length("x" * 141),
        )

    def test_fitToMaxLength_specialCharactersExpandBeyondMaxLength_returnsSanitizedAndTruncated(
        self,
    ):
        self.assertEqual(
            ExpandedIntendedUse(text="x" * 139 + "o", truncated=True),
            IntendedUsePatternExpander._fit_to_max_length("x" * 139 + "ö"),
        )

    def test_fitToMaxLength_truncationEndsOnSpace_trailingSpaceRemoved(self):
        self.assertEqual(
            ExpandedIntendedUse(text="x" * 139, truncated=True),
            IntendedUsePatternExpander._fit_to_max_length("x" * 139 + " yy"),
        )
