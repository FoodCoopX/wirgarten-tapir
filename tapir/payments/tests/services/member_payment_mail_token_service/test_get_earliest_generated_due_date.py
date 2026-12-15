import datetime
from unittest.mock import MagicMock, patch

from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.payments.services.month_payment_builder import MonthPaymentBuilder
from tapir.wirgarten.models import Payment
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest, mock_timezone


@patch.object(
    MonthPaymentBuilder, "build_payments_for_month", autospec=True, return_value=[]
)
class TestGetEarliestGeneratedDueDate(TapirUnitTest):
    def setUp(self) -> None:
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(year=2026, month=11, day=10))

    @staticmethod
    def _build_payment(due_date: datetime.date) -> Payment:
        return Payment(due_date=due_date)

    def test_getEarliestGeneratedDueDate_paymentsInCurrentMonth_returnsEarliestDueDate(
        self, mock_build_payments_for_month: MagicMock
    ):
        member = MemberFactory.build()
        cache = {}
        mock_build_payments_for_month.return_value = [
            self._build_payment(datetime.date(year=2026, month=12, day=5)),
            self._build_payment(datetime.date(year=2026, month=11, day=15)),
        ]

        result = MemberPaymentMailTokenService._get_earliest_generated_due_date(
            member=member, project_until=None, cache=cache
        )

        self.assertEqual(datetime.date(year=2026, month=11, day=15), result)
        mock_build_payments_for_month.assert_called_once_with(
            reference_date=datetime.date(year=2026, month=11, day=1),
            cache=cache,
            generated_payments=set(),
            member_id=member.id,
        )

    def test_getEarliestGeneratedDueDate_firstMonthsWithoutPayments_returnsDueDateOfFirstMonthWithPayments(
        self, mock_build_payments_for_month: MagicMock
    ):
        mock_build_payments_for_month.side_effect = [
            [],
            [],
            [self._build_payment(datetime.date(year=2027, month=1, day=5))],
        ]

        result = MemberPaymentMailTokenService._get_earliest_generated_due_date(
            member=MemberFactory.build(), project_until=None, cache={}
        )

        self.assertEqual(datetime.date(year=2027, month=1, day=5), result)
        self.assertEqual(
            [
                datetime.date(year=2026, month=11, day=1),
                datetime.date(year=2026, month=12, day=1),
                datetime.date(year=2027, month=1, day=1),
            ],
            [
                call.kwargs["reference_date"]
                for call in mock_build_payments_for_month.call_args_list
            ],
        )

    def test_getEarliestGeneratedDueDate_paymentDueBeforeToday_ignoresPayment(
        self, mock_build_payments_for_month: MagicMock
    ):
        past_payment = self._build_payment(datetime.date(year=2026, month=11, day=5))
        mock_build_payments_for_month.side_effect = [
            [past_payment],
            [self._build_payment(datetime.date(year=2026, month=12, day=5))],
        ]

        result = MemberPaymentMailTokenService._get_earliest_generated_due_date(
            member=MemberFactory.build(), project_until=None, cache={}
        )

        self.assertEqual(datetime.date(year=2026, month=12, day=5), result)
        self.assertEqual(
            {past_payment},
            mock_build_payments_for_month.call_args_list[1].kwargs[
                "generated_payments"
            ],
        )

    def test_getEarliestGeneratedDueDate_monthStartsAfterProjectUntil_stopsProjecting(
        self, mock_build_payments_for_month: MagicMock
    ):
        result = MemberPaymentMailTokenService._get_earliest_generated_due_date(
            member=MemberFactory.build(),
            project_until=datetime.date(year=2026, month=12, day=5),
            cache={},
        )

        self.assertIsNone(result)
        self.assertEqual(2, mock_build_payments_for_month.call_count)

    def test_getEarliestGeneratedDueDate_noPaymentsWithinAYear_returnsNone(
        self, mock_build_payments_for_month: MagicMock
    ):
        result = MemberPaymentMailTokenService._get_earliest_generated_due_date(
            member=MemberFactory.build(), project_until=None, cache={}
        )

        self.assertIsNone(result)
        self.assertEqual(
            MemberPaymentMailTokenService.MAX_MONTHS_TO_PROJECT,
            mock_build_payments_for_month.call_count,
        )
