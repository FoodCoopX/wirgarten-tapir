import datetime

from tapir.payments.config import IntendedUseTokens
from tapir.payments.services.intended_use_pattern_expander import (
    IntendedUsePatternExpander,
)
from tapir.payments.types import ExpandedIntendedUse
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestExpandPatternJoker(TapirIntegrationTest):
    def test_expandPatternJoker_resultLongerThanMaxLength_truncatedToMaxLength(self):
        GrowingPeriodFactory.create(start_date=datetime.date(year=2025, month=1, day=1))

        result = IntendedUsePatternExpander.expand_pattern_joker(
            pattern=f"{"a" * 141}{{{IntendedUseTokens.NUMBER_OF_JOKERS}}}",
            member=MemberFactory.create(),
            reference_date=datetime.date(year=2025, month=6, day=1),
            cache={},
        )

        self.assertEqual(ExpandedIntendedUse(text="a" * 140, truncated=True), result)
