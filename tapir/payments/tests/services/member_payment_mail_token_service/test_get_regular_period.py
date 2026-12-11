import datetime
from unittest.mock import MagicMock, patch

from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(
    MemberPaymentMailTokenService,
    "_get_date_after_all_starts_and_trials",
    autospec=True,
    return_value=None,
)
class TestGetRegularPeriod(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)
        GrowingPeriodFactory.create(start_date=datetime.date(year=2027, month=1, day=1))

    def _get_regular_period(
        self, rhythm: str
    ) -> tuple[datetime.date, datetime.date] | None:
        self._set_parameter(key=ParameterKeys.PAYMENT_DEFAULT_RHYTHM, value=rhythm)
        return MemberPaymentMailTokenService._get_regular_period(
            member=MemberFactory.create(), cache={}
        )

    def test_getRegularPeriod_noContracts_returnsNone(self, _: MagicMock):
        self.assertIsNone(
            self._get_regular_period(rhythm=MemberPaymentRhythm.Rhythm.MONTHLY)
        )

    def test_getRegularPeriod_referenceDateIsStartOfPeriod_returnsThatPeriod(
        self, mock_get_date_after_all_starts_and_trials: MagicMock
    ):
        mock_get_date_after_all_starts_and_trials.return_value = datetime.date(
            year=2027, month=2, day=1
        )

        self.assertEqual(
            (
                datetime.date(year=2027, month=2, day=1),
                datetime.date(year=2027, month=2, day=28),
            ),
            self._get_regular_period(rhythm=MemberPaymentRhythm.Rhythm.MONTHLY),
        )

    def test_getRegularPeriod_referenceDateWithinMonthlyPeriod_returnsNextMonth(
        self, mock_get_date_after_all_starts_and_trials: MagicMock
    ):
        mock_get_date_after_all_starts_and_trials.return_value = datetime.date(
            year=2027, month=2, day=15
        )

        self.assertEqual(
            (
                datetime.date(year=2027, month=3, day=1),
                datetime.date(year=2027, month=3, day=31),
            ),
            self._get_regular_period(rhythm=MemberPaymentRhythm.Rhythm.MONTHLY),
        )

    def test_getRegularPeriod_referenceDateWithinQuarterlyPeriod_returnsNextQuarter(
        self, mock_get_date_after_all_starts_and_trials: MagicMock
    ):
        mock_get_date_after_all_starts_and_trials.return_value = datetime.date(
            year=2027, month=2, day=15
        )

        self.assertEqual(
            (
                datetime.date(year=2027, month=4, day=1),
                datetime.date(year=2027, month=6, day=30),
            ),
            self._get_regular_period(rhythm=MemberPaymentRhythm.Rhythm.QUARTERLY),
        )

    def test_getRegularPeriod_yearlyRhythmStartingWithGrowingPeriod_returnsGrowingPeriod(
        self, mock_get_date_after_all_starts_and_trials: MagicMock
    ):
        mock_get_date_after_all_starts_and_trials.return_value = datetime.date(
            year=2027, month=1, day=1
        )

        self.assertEqual(
            (
                datetime.date(year=2027, month=1, day=1),
                datetime.date(year=2027, month=12, day=31),
            ),
            self._get_regular_period(rhythm=MemberPaymentRhythm.Rhythm.YEARLY),
        )
