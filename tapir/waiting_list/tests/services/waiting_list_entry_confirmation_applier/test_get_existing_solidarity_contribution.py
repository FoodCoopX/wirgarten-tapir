import datetime
from unittest.mock import patch, MagicMock

from tapir.solidarity_contribution.tests.factories import SolidarityContributionFactory
from tapir.utils.services.tapir_cache import TapirCache
from tapir.waiting_list.services.waiting_list_entry_confirmation_applier import (
    WaitingListEntryConfirmationApplier,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    TapirCache,
    "get_all_solidarity_contributions_for_member",
    autospec=True,
    return_value=[],
)
class TestGetExistingSolidarityContribution(TapirUnitTest):
    CONTRACT_START_DATE = datetime.date(year=2026, month=6, day=1)

    def test_getExistingSolidarityContribution_memberHasNoContribution_returnsNone(
        self, mock_get_all_solidarity_contributions_for_member: MagicMock
    ):
        cache = {}

        result = (
            WaitingListEntryConfirmationApplier.get_existing_solidarity_contribution(
                member_id="test_member_id",
                contract_start_date=self.CONTRACT_START_DATE,
                cache=cache,
            )
        )

        self.assertIsNone(result)
        mock_get_all_solidarity_contributions_for_member.assert_called_once_with(
            member_id="test_member_id", cache=cache
        )

    def test_getExistingSolidarityContribution_contributionEndsBeforeContractStart_returnsNone(
        self, mock_get_all_solidarity_contributions_for_member: MagicMock
    ):
        mock_get_all_solidarity_contributions_for_member.return_value = [
            SolidarityContributionFactory.build(
                start_date=datetime.date(year=2026, month=1, day=1),
                end_date=datetime.date(year=2026, month=5, day=31),
            )
        ]

        result = (
            WaitingListEntryConfirmationApplier.get_existing_solidarity_contribution(
                member_id="test_member_id",
                contract_start_date=self.CONTRACT_START_DATE,
                cache={},
            )
        )

        self.assertIsNone(result)

    def test_getExistingSolidarityContribution_contributionActiveAtContractStart_returnsIt(
        self, mock_get_all_solidarity_contributions_for_member: MagicMock
    ):
        past_contribution = SolidarityContributionFactory.build(
            start_date=datetime.date(year=2025, month=1, day=1),
            end_date=datetime.date(year=2025, month=12, day=31),
        )
        active_contribution = SolidarityContributionFactory.build(
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )
        later_contribution = SolidarityContributionFactory.build(
            start_date=datetime.date(year=2027, month=1, day=1),
            end_date=datetime.date(year=2027, month=12, day=31),
        )
        mock_get_all_solidarity_contributions_for_member.return_value = [
            later_contribution,
            past_contribution,
            active_contribution,
        ]

        result = (
            WaitingListEntryConfirmationApplier.get_existing_solidarity_contribution(
                member_id="test_member_id",
                contract_start_date=self.CONTRACT_START_DATE,
                cache={},
            )
        )

        self.assertEqual(active_contribution, result)

    def test_getExistingSolidarityContribution_contributionStartsAfterContractStart_returnsIt(
        self, mock_get_all_solidarity_contributions_for_member: MagicMock
    ):
        future_contribution = SolidarityContributionFactory.build(
            start_date=datetime.date(year=2026, month=7, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )
        mock_get_all_solidarity_contributions_for_member.return_value = [
            future_contribution
        ]

        result = (
            WaitingListEntryConfirmationApplier.get_existing_solidarity_contribution(
                member_id="test_member_id",
                contract_start_date=self.CONTRACT_START_DATE,
                cache={},
            )
        )

        self.assertEqual(future_contribution, result)
