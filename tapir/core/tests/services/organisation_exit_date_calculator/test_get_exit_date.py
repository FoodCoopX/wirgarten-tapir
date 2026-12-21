import datetime
from unittest.mock import patch, MagicMock

from tapir.core.config import (
    NOTICE_PERIOD_END_OF_MONTH,
    NOTICE_PERIOD_END_OF_QUARTER,
    NOTICE_PERIOD_END_OF_YEAR,
)
from tapir.core.services.organisation_exit_date_calculator import (
    OrganisationExitDateCalculator,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch(
    "tapir.core.services.organisation_exit_date_calculator.get_parameter_value",
    autospec=True,
)
class TestGetExitDate(TapirUnitTest):
    @staticmethod
    def set_notice_period(
        mock_get_parameter_value: MagicMock, months: int, end_of: str
    ):
        parameters = {
            ParameterKeys.ORGANISATION_NOTICE_PERIOD_MONTHS: months,
            ParameterKeys.ORGANISATION_NOTICE_PERIOD_END_OF: end_of,
        }
        mock_get_parameter_value.side_effect = lambda key, cache: parameters[key]

    def get_exit_date(self, cancellation_date: datetime.date):
        return OrganisationExitDateCalculator.get_exit_date(
            cancellation_date=cancellation_date, cache={}
        )

    def test_getExitDate_twelveMonthsToEndOfYear_returnsEndOfNextYear(
        self, mock_get_parameter_value: MagicMock
    ):
        self.set_notice_period(mock_get_parameter_value, 12, NOTICE_PERIOD_END_OF_YEAR)

        self.assertEqual(
            datetime.date(2027, 12, 31), self.get_exit_date(datetime.date(2026, 1, 1))
        )
        self.assertEqual(
            datetime.date(2027, 12, 31),
            self.get_exit_date(datetime.date(2026, 12, 31)),
        )

    def test_getExitDate_threeMonthsToEndOfYearCancelledBeforeOctober_returnsEndOfSameYear(
        self, mock_get_parameter_value: MagicMock
    ):
        self.set_notice_period(mock_get_parameter_value, 3, NOTICE_PERIOD_END_OF_YEAR)

        self.assertEqual(
            datetime.date(2026, 12, 31),
            self.get_exit_date(datetime.date(2026, 9, 30)),
        )

    def test_getExitDate_threeMonthsToEndOfYearCancelledInOctober_returnsEndOfNextYear(
        self, mock_get_parameter_value: MagicMock
    ):
        self.set_notice_period(mock_get_parameter_value, 3, NOTICE_PERIOD_END_OF_YEAR)

        self.assertEqual(
            datetime.date(2027, 12, 31),
            self.get_exit_date(datetime.date(2026, 10, 1)),
        )

    def test_getExitDate_threeMonthsToEndOfQuarter_returnsEndOfQuarterAfterNoticePeriod(
        self, mock_get_parameter_value: MagicMock
    ):
        self.set_notice_period(
            mock_get_parameter_value, 3, NOTICE_PERIOD_END_OF_QUARTER
        )

        self.assertEqual(
            datetime.date(2026, 6, 30), self.get_exit_date(datetime.date(2026, 1, 15))
        )
        self.assertEqual(
            datetime.date(2026, 6, 30), self.get_exit_date(datetime.date(2026, 3, 31))
        )
        self.assertEqual(
            datetime.date(2026, 9, 30), self.get_exit_date(datetime.date(2026, 4, 1))
        )

    def test_getExitDate_oneMonthToEndOfMonth_returnsEndOfFollowingMonth(
        self, mock_get_parameter_value: MagicMock
    ):
        self.set_notice_period(mock_get_parameter_value, 1, NOTICE_PERIOD_END_OF_MONTH)

        self.assertEqual(
            datetime.date(2026, 2, 28), self.get_exit_date(datetime.date(2026, 1, 31))
        )
        self.assertEqual(
            datetime.date(2026, 3, 31), self.get_exit_date(datetime.date(2026, 2, 1))
        )

    def test_getExitDate_noNoticePeriodToEndOfMonth_returnsEndOfSameMonth(
        self, mock_get_parameter_value: MagicMock
    ):
        self.set_notice_period(mock_get_parameter_value, 0, NOTICE_PERIOD_END_OF_MONTH)

        self.assertEqual(
            datetime.date(2026, 1, 31), self.get_exit_date(datetime.date(2026, 1, 15))
        )

    def test_getExitDate_unknownPeriodEnd_raisesError(
        self, mock_get_parameter_value: MagicMock
    ):
        self.set_notice_period(mock_get_parameter_value, 3, "week")

        with self.assertRaises(ValueError):
            self.get_exit_date(datetime.date(2026, 1, 15))
