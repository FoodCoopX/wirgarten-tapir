import datetime

from tapir.deliveries.services.growing_period_contract_counter import (
    GrowingPeriodContractCounter,
    GrowingPeriodContractCounts,
)
from tapir.solidarity_contribution.tests.factories import SolidarityContributionFactory
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestGrowingPeriodContractCounter(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )

    def test_countContracts_noContracts_returnsZeros(self):
        self.assertEqual(
            GrowingPeriodContractCounts(
                subscriptions=0, subscribed_members=0, solidarity_contributions=0
            ),
            GrowingPeriodContractCounter.count_contracts(self.growing_period),
        )

    def test_countContracts_memberHasSeveralSubscriptions_memberCountedOnce(self):
        member = MemberFactory.create()
        SubscriptionFactory.create_batch(
            size=2, member=member, period=self.growing_period
        )
        SubscriptionFactory.create(period=self.growing_period)

        result = GrowingPeriodContractCounter.count_contracts(self.growing_period)

        self.assertEqual(3, result.subscriptions)
        self.assertEqual(2, result.subscribed_members)

    def test_countContracts_subscriptionInOtherPeriod_notCounted(self):
        other_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=1, day=1),
            end_date=datetime.date(year=2027, month=12, day=31),
        )
        SubscriptionFactory.create(period=other_period)

        result = GrowingPeriodContractCounter.count_contracts(self.growing_period)

        self.assertEqual(0, result.subscriptions)
        self.assertEqual(0, result.subscribed_members)

    def test_countContracts_default_countsOnlySolidarityContributionsWithinPeriod(self):
        for start_date, end_date in [
            (datetime.date(2025, 1, 1), datetime.date(2025, 12, 31)),
            (datetime.date(2025, 7, 1), datetime.date(2026, 1, 1)),
            (datetime.date(2026, 12, 31), datetime.date(2027, 6, 30)),
            (datetime.date(2027, 1, 1), datetime.date(2027, 12, 31)),
        ]:
            SolidarityContributionFactory.create(
                start_date=start_date, end_date=end_date
            )

        result = GrowingPeriodContractCounter.count_contracts(self.growing_period)

        self.assertEqual(2, result.solidarity_contributions)
