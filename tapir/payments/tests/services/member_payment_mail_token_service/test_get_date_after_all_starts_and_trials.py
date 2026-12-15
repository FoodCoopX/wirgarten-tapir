import datetime
from unittest.mock import MagicMock, patch

from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.tests.factories import MemberFactory, SubscriptionFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest, mock_timezone


@patch.object(
    MemberPaymentMailTokenService,
    "_get_first_regular_day",
    autospec=True,
    side_effect=lambda contract, cache: contract.start_date,
)
@patch.object(
    TapirCache, "get_member_association_memberships", autospec=True, return_value=[]
)
@patch.object(
    TapirCache,
    "get_all_solidarity_contributions_for_member",
    autospec=True,
    return_value=[],
)
@patch.object(
    TapirCache, "get_all_subscriptions_for_member", autospec=True, return_value=[]
)
class TestGetDateAfterAllStartsAndTrials(TapirUnitTest):
    def setUp(self) -> None:
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(year=2026, month=11, day=10))

    def test_getDateAfterAllStartsAndTrials_noContracts_returnsNone(
        self, _: MagicMock, __: MagicMock, ___: MagicMock, ____: MagicMock
    ):
        result = MemberPaymentMailTokenService._get_date_after_all_starts_and_trials(
            member=MemberFactory.build(), cache={}
        )

        self.assertIsNone(result)

    def test_getDateAfterAllStartsAndTrials_severalContracts_returnsLatestFirstRegularDay(
        self,
        mock_get_all_subscriptions_for_member: MagicMock,
        mock_get_all_solidarity_contributions_for_member: MagicMock,
        mock_get_member_association_memberships: MagicMock,
        _: MagicMock,
    ):
        mock_get_all_subscriptions_for_member.return_value = [
            SubscriptionFactory.build(
                start_date=datetime.date(year=2026, month=12, day=1), end_date=None
            )
        ]
        mock_get_all_solidarity_contributions_for_member.return_value = [
            SolidarityContributionFactory.build(
                start_date=datetime.date(year=2027, month=2, day=1)
            )
        ]
        mock_get_member_association_memberships.return_value = [
            AssociationMembershipFactory.build(
                start_date=datetime.date(year=2027, month=1, day=1)
            )
        ]

        result = MemberPaymentMailTokenService._get_date_after_all_starts_and_trials(
            member=MemberFactory.build(), cache={}
        )

        self.assertEqual(datetime.date(year=2027, month=2, day=1), result)

    def test_getDateAfterAllStartsAndTrials_contractsEndedBeforeToday_areIgnored(
        self,
        mock_get_all_subscriptions_for_member: MagicMock,
        mock_get_all_solidarity_contributions_for_member: MagicMock,
        mock_get_member_association_memberships: MagicMock,
        _: MagicMock,
    ):
        start_date = datetime.date(year=2026, month=1, day=1)
        end_date = datetime.date(year=2026, month=11, day=9)
        mock_get_all_subscriptions_for_member.return_value = [
            SubscriptionFactory.build(start_date=start_date, end_date=end_date)
        ]
        mock_get_all_solidarity_contributions_for_member.return_value = [
            SolidarityContributionFactory.build(
                start_date=start_date, end_date=end_date
            )
        ]
        mock_get_member_association_memberships.return_value = [
            AssociationMembershipFactory.build(start_date=start_date, end_date=end_date)
        ]

        result = MemberPaymentMailTokenService._get_date_after_all_starts_and_trials(
            member=MemberFactory.build(), cache={}
        )

        self.assertIsNone(result)
