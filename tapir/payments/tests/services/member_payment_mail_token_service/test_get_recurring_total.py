import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.payments.services.month_payment_builder_association_membership import (
    MonthPaymentBuilderAssociationMembership,
)
from tapir.payments.services.month_payment_builder_solidarity_contributions import (
    MonthPaymentBuilderSolidarityContributions,
)
from tapir.payments.services.month_payment_builder_subscriptions import (
    MonthPaymentBuilderSubscriptions,
)
from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.constants import CUSTOM_CYCLE, WEEKLY
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    ProductFactory,
    ProductTypeFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    MemberPaymentMailTokenService,
    "_get_delivery_charges_total",
    autospec=True,
    return_value=Decimal("8"),
)
@patch.object(
    MonthPaymentBuilderAssociationMembership,
    "get_total_to_pay",
    autospec=True,
    return_value=Decimal("4"),
)
@patch.object(
    MonthPaymentBuilderSolidarityContributions,
    "get_total_to_pay",
    autospec=True,
    return_value=Decimal("2"),
)
@patch.object(
    MonthPaymentBuilderSubscriptions,
    "get_total_to_pay",
    autospec=True,
    return_value=Decimal("1"),
)
@patch.object(
    TapirCache, "get_member_association_memberships", autospec=True, return_value=[]
)
@patch.object(
    MonthPaymentBuilderSolidarityContributions,
    "get_solidarity_contributions_for_this_and_the_next_growing_period",
    autospec=True,
    return_value=[],
)
@patch.object(
    MonthPaymentBuilderSubscriptions,
    "get_current_and_renewed_subscriptions_ignoring_trial_state",
    autospec=True,
    return_value=set(),
)
class TestGetRecurringTotal(TapirUnitTest):
    RANGE_START = datetime.date(year=2027, month=1, day=1)
    RANGE_END = datetime.date(year=2027, month=3, day=31)

    def _get_recurring_total(self, member: Member, cache: dict) -> Decimal:
        return MemberPaymentMailTokenService._get_recurring_total(
            member=member,
            range_start=self.RANGE_START,
            range_end=self.RANGE_END,
            cache=cache,
        )

    @staticmethod
    def _build_cache(delivery_charges_enabled: bool) -> dict:
        cache = {}
        mock_parameter_value(
            cache=cache,
            key=ParameterKeys.DELIVERY_CHARGE_PER_PICKUP_LOCATION_ENABLED,
            value=delivery_charges_enabled,
        )
        return cache

    def test_getRecurringTotal_deliveryChargesDisabled_returnsSumOfContractTotals(
        self,
        mock_get_subscriptions: MagicMock,
        mock_get_solidarity_contributions: MagicMock,
        mock_get_association_memberships: MagicMock,
        mock_subscriptions_total: MagicMock,
        mock_solidarity_contributions_total: MagicMock,
        mock_association_memberships_total: MagicMock,
        mock_get_delivery_charges_total: MagicMock,
    ):
        member = MemberFactory.build()
        cache = self._build_cache(delivery_charges_enabled=False)
        subscription = SubscriptionFactory.build(member=member)
        own_contribution = SolidarityContributionFactory.build(member=member)
        own_contribution.member_id = member.id
        other_contribution = SolidarityContributionFactory.build()
        membership = AssociationMembershipFactory.build(member=member)
        mock_get_subscriptions.return_value = {subscription}
        mock_get_solidarity_contributions.return_value = [
            own_contribution,
            other_contribution,
        ]
        mock_get_association_memberships.return_value = [membership]

        result = self._get_recurring_total(member=member, cache=cache)

        self.assertEqual(Decimal("7"), result)
        mock_get_subscriptions.assert_called_once_with(
            cache=cache, first_of_month=self.RANGE_START, member_id=member.id
        )
        mock_get_solidarity_contributions.assert_called_once_with(
            cache=cache, first_of_month=self.RANGE_START, is_in_trial=False
        )
        mock_subscriptions_total.assert_called_once_with(
            range_start=self.RANGE_START,
            range_end=self.RANGE_END,
            contracts=[subscription],
            cache=cache,
        )
        mock_solidarity_contributions_total.assert_called_once_with(
            range_start=self.RANGE_START,
            range_end=self.RANGE_END,
            contracts=[own_contribution],
            cache=cache,
        )
        mock_association_memberships_total.assert_called_once_with(
            range_start=self.RANGE_START,
            range_end=self.RANGE_END,
            contracts=[membership],
            cache=cache,
        )
        mock_get_delivery_charges_total.assert_not_called()

    def test_getRecurringTotal_deliveryChargesEnabled_addsDeliveryCharges(
        self,
        mock_get_subscriptions: MagicMock,
        _: MagicMock,
        __: MagicMock,
        ___: MagicMock,
        ____: MagicMock,
        _____: MagicMock,
        mock_get_delivery_charges_total: MagicMock,
    ):
        member = MemberFactory.build()
        cache = self._build_cache(delivery_charges_enabled=True)
        subscription = SubscriptionFactory.build(member=member)
        mock_get_subscriptions.return_value = {subscription}

        result = self._get_recurring_total(member=member, cache=cache)

        self.assertEqual(Decimal("15"), result)
        mock_get_delivery_charges_total.assert_called_once_with(
            member=member,
            subscriptions=[subscription],
            range_start=self.RANGE_START,
            range_end=self.RANGE_END,
            cache=cache,
        )

    def test_getRecurringTotal_customCycleSubscription_isExcluded(
        self,
        mock_get_subscriptions: MagicMock,
        _: MagicMock,
        __: MagicMock,
        mock_subscriptions_total: MagicMock,
        ___: MagicMock,
        ____: MagicMock,
        _____: MagicMock,
    ):
        member = MemberFactory.build()
        cache = self._build_cache(delivery_charges_enabled=False)
        weekly_subscription = SubscriptionFactory.build(
            member=member,
            product=ProductFactory.build(
                type=ProductTypeFactory.build(delivery_cycle=WEEKLY[0])
            ),
        )
        custom_cycle_subscription = SubscriptionFactory.build(
            member=member,
            product=ProductFactory.build(
                type=ProductTypeFactory.build(delivery_cycle=CUSTOM_CYCLE[0])
            ),
        )
        mock_get_subscriptions.return_value = {
            weekly_subscription,
            custom_cycle_subscription,
        }

        self._get_recurring_total(member=member, cache=cache)

        mock_subscriptions_total.assert_called_once_with(
            range_start=self.RANGE_START,
            range_end=self.RANGE_END,
            contracts=[weekly_subscription],
            cache=cache,
        )
