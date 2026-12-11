import datetime
from unittest.mock import MagicMock, patch

from tapir.mail.tests.factories import StaticSegmentRecipientFactory

from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    MemberPaymentMailTokenService,
    "_get_earliest_generated_due_date",
    autospec=True,
    return_value=None,
)
@patch.object(
    MemberPaymentMailTokenService,
    "_get_earliest_stored_due_date",
    autospec=True,
    return_value=None,
)
class TestGetNextDebitDate(TapirUnitTest):
    def test_getNextDebitDate_recipientIsNotAMember_returnsNoDebitText(
        self,
        mock_get_earliest_stored_due_date: MagicMock,
        mock_get_earliest_generated_due_date: MagicMock,
    ):
        result = MemberPaymentMailTokenService.get_next_debit_date(
            recipient=StaticSegmentRecipientFactory.build(), cache={}
        )

        self.assertEqual(MemberPaymentMailTokenService.NO_DEBIT_TEXT, result)
        mock_get_earliest_stored_due_date.assert_not_called()
        mock_get_earliest_generated_due_date.assert_not_called()

    def test_getNextDebitDate_noPayments_returnsNoDebitText(
        self,
        _: MagicMock,
        __: MagicMock,
    ):
        result = MemberPaymentMailTokenService.get_next_debit_date(
            recipient=MemberFactory.build(), cache={}
        )

        self.assertEqual(MemberPaymentMailTokenService.NO_DEBIT_TEXT, result)

    def test_getNextDebitDate_onlyStoredPayment_returnsStoredDueDate(
        self,
        mock_get_earliest_stored_due_date: MagicMock,
        mock_get_earliest_generated_due_date: MagicMock,
    ):
        member = MemberFactory.build()
        cache = {}
        stored_due_date = datetime.date(year=2027, month=1, day=5)
        mock_get_earliest_stored_due_date.return_value = stored_due_date

        result = MemberPaymentMailTokenService.get_next_debit_date(
            recipient=member, cache=cache
        )

        self.assertEqual("05.01.2027", result)
        mock_get_earliest_stored_due_date.assert_called_once_with(
            member=member, cache=cache
        )
        mock_get_earliest_generated_due_date.assert_called_once_with(
            member=member, project_until=stored_due_date, cache=cache
        )

    def test_getNextDebitDate_onlyGeneratedPayment_returnsGeneratedDueDate(
        self,
        _: MagicMock,
        mock_get_earliest_generated_due_date: MagicMock,
    ):
        mock_get_earliest_generated_due_date.return_value = datetime.date(
            year=2027, month=2, day=5
        )

        result = MemberPaymentMailTokenService.get_next_debit_date(
            recipient=MemberFactory.build(), cache={}
        )

        self.assertEqual("05.02.2027", result)

    def test_getNextDebitDate_storedAndGeneratedPayments_returnsEarliestDueDate(
        self,
        mock_get_earliest_stored_due_date: MagicMock,
        mock_get_earliest_generated_due_date: MagicMock,
    ):
        mock_get_earliest_stored_due_date.return_value = datetime.date(
            year=2027, month=3, day=5
        )
        mock_get_earliest_generated_due_date.return_value = datetime.date(
            year=2027, month=2, day=5
        )

        result = MemberPaymentMailTokenService.get_next_debit_date(
            recipient=MemberFactory.build(), cache={}
        )

        self.assertEqual("05.02.2027", result)
