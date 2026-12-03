from django.utils import timezone

from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    UnconfirmedChangesProvider,
)
from tapir.wirgarten.models import SubscriptionChangeLogEntry, CoopShareTransaction
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    SubscriptionFactory,
    MemberFactory,
    CoopShareTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestGetNumberOfMembersWithPendingChanges(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_getNumberOfMembersWithPendingChanges_noChanges_returnsZero(self):
        SubscriptionFactory.create(cancellation_ts=None, admin_confirmed=timezone.now())

        self.assertEqual(
            0, UnconfirmedChangesProvider.get_number_of_members_with_pending_changes()
        )

    def test_getNumberOfMembersWithPendingChanges_default_countsEachMemberWithChangesOnce(
        self,
    ):
        cancellation = SubscriptionFactory.create(
            cancellation_ts=timezone.now(), cancellation_admin_confirmed=None
        )
        SubscriptionFactory.create(
            member=cancellation.member, cancellation_ts=None, admin_confirmed=None
        )
        SubscriptionFactory.create(cancellation_ts=None, admin_confirmed=None)
        SubscriptionChangeLogEntry.objects.create(
            change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
            subscriptions="test",
            admin_confirmed=None,
            user=MemberFactory.create(),
        )
        CoopShareTransactionFactory.create(
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            admin_confirmed=None,
            member=cancellation.member,
        )
        CoopShareTransactionFactory.create(
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            admin_confirmed=None,
        )
        SolidarityContributionFactory.create(
            member=cancellation.member, admin_confirmed=None
        )
        SolidarityContributionFactory.create(admin_confirmed=None)
        SolidarityContributionFactory.create(admin_confirmed=timezone.now())
        SubscriptionFactory.create(
            cancellation_ts=timezone.now(), cancellation_admin_confirmed=timezone.now()
        )

        result = UnconfirmedChangesProvider.get_number_of_members_with_pending_changes()

        self.assertEqual(5, result)
        self.assertEqual(
            len(
                UnconfirmedChangesProvider.get_pending_changes_by_member(
                    member_ids=None
                )
            ),
            result,
        )
