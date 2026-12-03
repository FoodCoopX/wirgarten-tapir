import datetime
from unittest.mock import patch, MagicMock

from tapir.solidarity_contribution.tests.factories import SolidarityContributionFactory
from tapir.utils.services.tapir_cache import TapirCache
from tapir.waiting_list.services.waiting_list_entry_confirmation_applier import (
    WaitingListEntryConfirmationApplier,
)
from tapir.waiting_list.tests.factories import WaitingListEntryFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest, mock_timezone


@patch.object(
    TapirCache,
    "get_all_solidarity_contributions_for_member",
    autospec=True,
    return_value=[],
)
class TestShouldAskForSolidarityContribution(TapirUnitTest):
    def setUp(self) -> None:
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(year=2026, month=5, day=12))

    def test_shouldAskForSolidarityContribution_entryHasNoMember_returnsTrue(
        self, mock_get_all_solidarity_contributions_for_member: MagicMock
    ):
        result = (
            WaitingListEntryConfirmationApplier.should_ask_for_solidarity_contribution(
                waiting_list_entry=WaitingListEntryFactory.build(member_id=None),
                cache={},
            )
        )

        self.assertTrue(result)
        mock_get_all_solidarity_contributions_for_member.assert_not_called()

    def test_shouldAskForSolidarityContribution_memberHasNoContribution_returnsTrue(
        self, mock_get_all_solidarity_contributions_for_member: MagicMock
    ):
        cache = {}

        result = (
            WaitingListEntryConfirmationApplier.should_ask_for_solidarity_contribution(
                waiting_list_entry=WaitingListEntryFactory.build(
                    member_id="test_member_id"
                ),
                cache=cache,
            )
        )

        self.assertTrue(result)
        mock_get_all_solidarity_contributions_for_member.assert_called_once_with(
            member_id="test_member_id", cache=cache
        )

    def test_shouldAskForSolidarityContribution_contributionEndedYesterday_returnsTrue(
        self, mock_get_all_solidarity_contributions_for_member: MagicMock
    ):
        mock_get_all_solidarity_contributions_for_member.return_value = [
            SolidarityContributionFactory.build(
                start_date=datetime.date(year=2025, month=5, day=12),
                end_date=datetime.date(year=2026, month=5, day=11),
            )
        ]

        result = (
            WaitingListEntryConfirmationApplier.should_ask_for_solidarity_contribution(
                waiting_list_entry=WaitingListEntryFactory.build(
                    member_id="test_member_id"
                ),
                cache={},
            )
        )

        self.assertTrue(result)

    def test_shouldAskForSolidarityContribution_contributionEndsToday_returnsFalse(
        self, mock_get_all_solidarity_contributions_for_member: MagicMock
    ):
        mock_get_all_solidarity_contributions_for_member.return_value = [
            SolidarityContributionFactory.build(
                start_date=datetime.date(year=2025, month=5, day=13),
                end_date=datetime.date(year=2026, month=5, day=12),
            )
        ]

        result = (
            WaitingListEntryConfirmationApplier.should_ask_for_solidarity_contribution(
                waiting_list_entry=WaitingListEntryFactory.build(
                    member_id="test_member_id"
                ),
                cache={},
            )
        )

        self.assertFalse(result)

    def test_shouldAskForSolidarityContribution_contributionStartsInTheFuture_returnsFalse(
        self, mock_get_all_solidarity_contributions_for_member: MagicMock
    ):
        mock_get_all_solidarity_contributions_for_member.return_value = [
            SolidarityContributionFactory.build(
                start_date=datetime.date(year=2026, month=6, day=1),
                end_date=datetime.date(year=2026, month=12, day=31),
            )
        ]

        result = (
            WaitingListEntryConfirmationApplier.should_ask_for_solidarity_contribution(
                waiting_list_entry=WaitingListEntryFactory.build(
                    member_id="test_member_id"
                ),
                cache={},
            )
        )

        self.assertFalse(result)
