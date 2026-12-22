import datetime

from tapir.core.config import LEGAL_STATUS_ASSOCIATION, LEGAL_STATUS_COOPERATIVE
from tapir.subscriptions.services.trial_period_notice_builder import (
    TrialPeriodNoticeBuilder,
)
from tapir.subscriptions.types import TrialPeriodNoticeEntry
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    CoopShareTransactionFactory,
    GrowingPeriodFactory,
    MemberFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestBuildEntries(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, datetime.datetime(year=2026, month=12, day=22))
        self._set_parameter(ParameterKeys.TRIAL_PERIOD_ENABLED, True)
        self._set_parameter(ParameterKeys.TRIAL_PERIOD_DURATION, 4)
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_COOPERATIVE
        )
        self.member = MemberFactory.create()
        self.growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=6, day=29),
            end_date=datetime.date(year=2027, month=6, day=27),
        )

    def _create_subscription(self, **kwargs):
        return SubscriptionFactory.create(
            **{
                "member": self.member,
                "period": self.growing_period,
                "start_date": datetime.date(year=2026, month=12, day=14),
                "quantity": 1,
                "product__name": "M-Anteil",
                **kwargs,
            }
        )

    def test_buildEntries_contractsWithDifferentTrialEnds_returnsOneEntryPerContractSortedByDate(
        self,
    ):
        self._create_subscription(
            start_date=datetime.date(year=2026, month=12, day=21),
            quantity=2,
            product__name="Brot",
        )
        self._create_subscription()

        self.assertEqual(
            [
                TrialPeriodNoticeEntry(
                    label="1 × M-Anteil",
                    trial_end_date=datetime.date(year=2027, month=1, day=10),
                ),
                TrialPeriodNoticeEntry(
                    label="2 × Brot",
                    trial_end_date=datetime.date(year=2027, month=1, day=17),
                ),
            ],
            TrialPeriodNoticeBuilder.build_entries(member=self.member, cache={}),
        )

    def test_buildEntries_trialOver_returnsNoEntry(self):
        self._create_subscription(start_date=datetime.date(year=2026, month=11, day=23))

        self.assertEqual(
            [], TrialPeriodNoticeBuilder.build_entries(member=self.member, cache={})
        )

    def test_buildEntries_lastDayOfTrial_returnsEntry(self):
        mock_timezone(self, datetime.datetime(year=2027, month=1, day=10))
        self._create_subscription()

        self.assertEqual(
            1,
            len(TrialPeriodNoticeBuilder.build_entries(member=self.member, cache={})),
        )

    def test_buildEntries_contractAlreadyCancelled_returnsNoEntry(self):
        self._create_subscription(
            cancellation_ts=datetime.datetime(
                year=2026, month=12, day=20, tzinfo=datetime.timezone.utc
            ),
            end_date=datetime.date(year=2026, month=12, day=27),
        )

        self.assertEqual(
            [], TrialPeriodNoticeBuilder.build_entries(member=self.member, cache={})
        )

    def test_buildEntries_contractRenewedDuringTrial_returnsSingleEntry(self):
        subscription = self._create_subscription(
            end_date=datetime.date(year=2026, month=12, day=27)
        )
        trial_end_date = datetime.date(year=2027, month=1, day=10)
        self._create_subscription(
            product=subscription.product,
            start_date=datetime.date(year=2026, month=12, day=28),
            trial_end_date_override=trial_end_date,
        )

        self.assertEqual(
            [
                TrialPeriodNoticeEntry(
                    label="1 × M-Anteil", trial_end_date=trial_end_date
                )
            ],
            TrialPeriodNoticeBuilder.build_entries(member=self.member, cache={}),
        )

    def test_buildEntries_otherMemberInTrial_returnsNoEntry(self):
        self._create_subscription(member=MemberFactory.create())

        self.assertEqual(
            [], TrialPeriodNoticeBuilder.build_entries(member=self.member, cache={})
        )

    def test_buildEntries_coopEntryInTheFuture_returnsMembershipUntilDayBeforeEntry(
        self,
    ):
        CoopShareTransactionFactory.create(
            member=self.member, valid_at=datetime.date(year=2027, month=1, day=11)
        )

        self.assertEqual(
            [
                TrialPeriodNoticeEntry(
                    label="Beitrittserklärung zur Genossenschaft",
                    trial_end_date=datetime.date(year=2027, month=1, day=10),
                )
            ],
            TrialPeriodNoticeBuilder.build_entries(member=self.member, cache={}),
        )

    def test_buildEntries_alreadyCoopMember_returnsNoEntry(self):
        CoopShareTransactionFactory.create(
            member=self.member, valid_at=datetime.date(year=2026, month=12, day=22)
        )

        self.assertEqual(
            [], TrialPeriodNoticeBuilder.build_entries(member=self.member, cache={})
        )

    def test_buildEntries_organisationIsAssociation_returnsNoCoopMembership(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        CoopShareTransactionFactory.create(
            member=self.member, valid_at=datetime.date(year=2027, month=1, day=11)
        )

        self.assertEqual(
            [], TrialPeriodNoticeBuilder.build_entries(member=self.member, cache={})
        )

    def test_buildEntries_trialPeriodDisabled_returnsNoEntry(self):
        self._set_parameter(ParameterKeys.TRIAL_PERIOD_ENABLED, False)
        self._create_subscription()
        CoopShareTransactionFactory.create(
            member=self.member, valid_at=datetime.date(year=2027, month=1, day=11)
        )

        self.assertEqual(
            [], TrialPeriodNoticeBuilder.build_entries(member=self.member, cache={})
        )
