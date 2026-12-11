import datetime
from unittest.mock import MagicMock, patch

from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.wirgarten.tests.factories import SubscriptionFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    TrialPeriodManager,
    "get_last_day_of_trial_period",
    autospec=True,
    return_value=None,
)
class TestGetFirstRegularDay(TapirUnitTest):
    START_DATE = datetime.date(year=2026, month=11, day=16)

    def test_getFirstRegularDay_associationMembership_returnsStartDate(
        self, mock_get_last_day_of_trial_period: MagicMock
    ):
        membership = AssociationMembershipFactory.build(start_date=self.START_DATE)

        result = MemberPaymentMailTokenService._get_first_regular_day(
            contract=membership, cache={}
        )

        self.assertEqual(self.START_DATE, result)
        mock_get_last_day_of_trial_period.assert_not_called()

    def test_getFirstRegularDay_contractWithoutTrial_returnsStartDate(
        self, mock_get_last_day_of_trial_period: MagicMock
    ):
        subscription = SubscriptionFactory.build(start_date=self.START_DATE)
        cache = {}

        result = MemberPaymentMailTokenService._get_first_regular_day(
            contract=subscription, cache=cache
        )

        self.assertEqual(self.START_DATE, result)
        mock_get_last_day_of_trial_period.assert_called_once_with(
            contract=subscription, cache=cache
        )

    def test_getFirstRegularDay_contractWithTrial_returnsDayAfterTrialEnd(
        self, mock_get_last_day_of_trial_period: MagicMock
    ):
        mock_get_last_day_of_trial_period.return_value = datetime.date(
            year=2026, month=12, day=13
        )

        result = MemberPaymentMailTokenService._get_first_regular_day(
            contract=SolidarityContributionFactory.build(start_date=self.START_DATE),
            cache={},
        )

        self.assertEqual(datetime.date(year=2026, month=12, day=14), result)

    def test_getFirstRegularDay_trialEndsBeforeStart_returnsStartDate(
        self, mock_get_last_day_of_trial_period: MagicMock
    ):
        mock_get_last_day_of_trial_period.return_value = datetime.date(
            year=2026, month=11, day=1
        )

        result = MemberPaymentMailTokenService._get_first_regular_day(
            contract=SubscriptionFactory.build(start_date=self.START_DATE), cache={}
        )

        self.assertEqual(self.START_DATE, result)
