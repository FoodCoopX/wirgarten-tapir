import datetime
from unittest.mock import patch, MagicMock

from tapir.payments.services.payment_due_date_calculator import PaymentDueDateCalculator
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestGetFirstDueDateOnOrAfter(TapirUnitTest):
    @patch(
        "tapir.payments.services.payment_due_date_calculator.get_parameter_value",
        autospec=True,
    )
    def test_getFirstDueDateOnOrAfter_sharesValidBeforePaymentDueDayOfMonth_returnsDateInSameMonth(
        self, mock_get_parameter_value: MagicMock
    ):
        mock_get_parameter_value.return_value = 12
        shares_valid_at = datetime.date(2024, 8, 6)
        cache = {}

        result = PaymentDueDateCalculator.get_first_due_date_on_or_after(
            earliest_date=shares_valid_at, cache=cache
        )

        self.assertEqual(result, datetime.date(2024, 8, 12))
        mock_get_parameter_value.assert_called_once_with(
            ParameterKeys.PAYMENT_DUE_DAY, cache=cache
        )

    @patch(
        "tapir.payments.services.payment_due_date_calculator.get_parameter_value",
        autospec=True,
    )
    def test_getFirstDueDateOnOrAfter_sharesValidAfterPaymentDueDayOfMonth_returnsDateInFollowingMonth(
        self, mock_get_parameter_value: MagicMock
    ):
        mock_get_parameter_value.return_value = 12
        shares_valid_at = datetime.date(2024, 8, 13)
        cache = {}

        result = PaymentDueDateCalculator.get_first_due_date_on_or_after(
            earliest_date=shares_valid_at, cache=cache
        )

        self.assertEqual(result, datetime.date(2024, 9, 12))
        mock_get_parameter_value.assert_called_once_with(
            ParameterKeys.PAYMENT_DUE_DAY, cache=cache
        )

    @patch(
        "tapir.payments.services.payment_due_date_calculator.get_parameter_value",
        autospec=True,
    )
    def test_getFirstDueDateOnOrAfter_sharesValidOnPaymentDueDayOfMonth_returnsDateInSameMonth(
        self, mock_get_parameter_value: MagicMock
    ):
        mock_get_parameter_value.return_value = 12
        shares_valid_at = datetime.date(2024, 8, 12)
        cache = {}

        result = PaymentDueDateCalculator.get_first_due_date_on_or_after(
            earliest_date=shares_valid_at, cache=cache
        )

        self.assertEqual(result, datetime.date(2024, 8, 12))
        mock_get_parameter_value.assert_called_once_with(
            ParameterKeys.PAYMENT_DUE_DAY, cache=cache
        )
