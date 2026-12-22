import datetime

from tapir.associations.services.association_membership_cancellation_manager import (
    AssociationMembershipCancellationManager,
)
from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestGetLastDayToWithdrawFromJoining(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.member = MemberFactory.create()

    def _get_last_day(self, reference_date: datetime.date):
        return AssociationMembershipCancellationManager.get_last_day_to_withdraw_from_joining(
            member=self.member, reference_date=reference_date, cache={}
        )

    def test_getLastDayToWithdrawFromJoining_startInTheFuture_returnsDayBeforeStart(
        self,
    ):
        AssociationMembershipFactory.create(
            member=self.member, start_date=datetime.date(year=2027, month=2, day=15)
        )

        self.assertEqual(
            datetime.date(year=2027, month=2, day=14),
            self._get_last_day(datetime.date(year=2027, month=2, day=14)),
        )

    def test_getLastDayToWithdrawFromJoining_membershipStarted_returnsNone(self):
        AssociationMembershipFactory.create(
            member=self.member, start_date=datetime.date(year=2027, month=2, day=15)
        )

        self.assertIsNone(self._get_last_day(datetime.date(year=2027, month=2, day=15)))

    def test_getLastDayToWithdrawFromJoining_noMembership_returnsNone(self):
        self.assertIsNone(self._get_last_day(datetime.date(year=2027, month=2, day=14)))

    def test_getLastDayToWithdrawFromJoining_activeMemberWithFutureTypeChange_returnsNone(
        self,
    ):
        AssociationMembershipFactory.create(
            member=self.member,
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2027, month=2, day=14),
        )
        AssociationMembershipFactory.create(
            member=self.member, start_date=datetime.date(year=2027, month=2, day=15)
        )

        self.assertIsNone(
            self._get_last_day(datetime.date(year=2026, month=12, day=22))
        )

    def test_getLastDayToWithdrawFromJoining_futureMembershipCancelled_returnsNone(
        self,
    ):
        AssociationMembershipFactory.create(
            member=self.member,
            start_date=datetime.date(year=2027, month=2, day=15),
            end_date=datetime.date(year=2027, month=6, day=30),
            cancellation_ts=datetime.datetime(
                year=2026, month=12, day=20, tzinfo=datetime.timezone.utc
            ),
        )

        self.assertIsNone(
            self._get_last_day(datetime.date(year=2026, month=12, day=22))
        )
