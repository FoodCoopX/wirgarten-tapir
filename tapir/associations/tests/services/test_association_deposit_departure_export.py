import datetime

from tapir.associations.models import AssociationDepositTransaction
from tapir.associations.services.association_deposit_departure_export import (
    AssociationDepositDepartureExport,
)
from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import GrowingPeriodFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestAssociationDepositDepartureExport(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(2026, 11, 23, 12))
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)

    def test_getMembers_nonCalendarGrowingPeriod_includesBothBoundariesOnly(self):
        GrowingPeriodFactory.create(
            start_date=datetime.date(2025, 3, 1), end_date=datetime.date(2026, 2, 28)
        )
        GrowingPeriodFactory.create(
            start_date=datetime.date(2026, 3, 1), end_date=datetime.date(2027, 2, 28)
        )
        memberships = []
        for end_date in [
            datetime.date(2025, 2, 28),
            datetime.date(2025, 3, 1),
            datetime.date(2026, 2, 28),
            datetime.date(2026, 3, 1),
        ]:
            membership = AssociationMembershipFactory.create(
                start_date=datetime.date(2024, 1, 1), end_date=end_date
            )
            AssociationDepositTransaction.objects.create(
                member=membership.member,
                transaction_type=AssociationDepositTransaction.Type.IMPORT,
                amount=200,
                valid_at=membership.start_date,
            )
            memberships.append(membership)

        result = AssociationDepositDepartureExport.get_members(
            reference_datetime=datetime.datetime(2026, 11, 23, 12)
        )

        self.assertCountEqual(
            [memberships[1].member_id, memberships[2].member_id],
            result.values_list("pk", flat=True),
        )

    def test_getMembers_noCompletedGrowingPeriod_returnsEmptyQueryset(self):
        GrowingPeriodFactory.create(
            start_date=datetime.date(2026, 3, 1), end_date=datetime.date(2027, 2, 28)
        )

        result = AssociationDepositDepartureExport.get_members(
            reference_datetime=datetime.datetime(2026, 11, 23, 12)
        )

        self.assertFalse(result.exists())

    def test_getMembers_membershipTypeChanged_excludesContinuingMember(self):
        GrowingPeriodFactory.create(
            start_date=datetime.date(2025, 3, 1), end_date=datetime.date(2026, 2, 28)
        )
        previous = AssociationMembershipFactory.create(
            start_date=datetime.date(2025, 1, 1), end_date=datetime.date(2025, 6, 30)
        )
        AssociationMembershipFactory.create(
            member=previous.member, start_date=datetime.date(2025, 7, 1), end_date=None
        )
        departed = AssociationMembershipFactory.create(
            start_date=datetime.date(2025, 1, 1), end_date=datetime.date(2025, 12, 31)
        )
        for membership in [previous, departed]:
            AssociationDepositTransaction.objects.create(
                member=membership.member,
                transaction_type=AssociationDepositTransaction.Type.IMPORT,
                amount=200,
                valid_at=membership.start_date,
            )

        members = AssociationDepositDepartureExport.get_members(
            reference_datetime=datetime.datetime(2026, 11, 23, 12)
        )

        self.assertQuerySetEqual(members, [departed.member], ordered=False)

    def test_getMembers_departedWithOnlyUnpaidDeposit_excludesUnreceivedMoney(self):
        GrowingPeriodFactory.create(
            start_date=datetime.date(2025, 3, 1), end_date=datetime.date(2026, 2, 28)
        )
        membership = AssociationMembershipFactory.create(
            start_date=datetime.date(2025, 3, 1), end_date=datetime.date(2026, 2, 28)
        )
        AssociationDepositTransaction.objects.create(
            member=membership.member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT_OUTSTANDING,
            amount=200,
            valid_at=membership.start_date,
        )

        members = AssociationDepositDepartureExport.get_members(
            reference_datetime=datetime.datetime(2026, 11, 23, 12)
        )

        self.assertFalse(members.exists())
