import datetime
from unittest.mock import MagicMock, patch

from tapir.coop.services.coop_membership_cancellation_manager import (
    CoopMembershipCancellationManager,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestGetLastDayToCancelCoopMembership(TapirUnitTest):
    @patch.object(
        CoopMembershipCancellationManager, "get_coop_entry_date", autospec=True
    )
    def test_getLastDayToCancelCoopMembership_entryInTheFuture_returnsDayBeforeEntry(
        self, mock_get_coop_entry_date: MagicMock
    ):
        mock_get_coop_entry_date.return_value = datetime.date(
            year=2027, month=1, day=11
        )

        result = (
            CoopMembershipCancellationManager.get_last_day_to_cancel_coop_membership(
                member=MagicMock(),
                reference_date=datetime.date(year=2027, month=1, day=10),
                cache={},
            )
        )

        self.assertEqual(datetime.date(year=2027, month=1, day=10), result)

    @patch.object(
        CoopMembershipCancellationManager, "get_coop_entry_date", autospec=True
    )
    def test_getLastDayToCancelCoopMembership_alreadyMember_returnsNone(
        self, mock_get_coop_entry_date: MagicMock
    ):
        mock_get_coop_entry_date.return_value = datetime.date(
            year=2027, month=1, day=11
        )

        result = (
            CoopMembershipCancellationManager.get_last_day_to_cancel_coop_membership(
                member=MagicMock(),
                reference_date=datetime.date(year=2027, month=1, day=11),
                cache={},
            )
        )

        self.assertIsNone(result)
