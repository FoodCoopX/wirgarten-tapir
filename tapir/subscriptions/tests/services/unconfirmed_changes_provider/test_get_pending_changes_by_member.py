from django.utils import timezone

from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    UnconfirmedChangesProvider,
)
from tapir.wirgarten.models import (
    SubscriptionChangeLogEntry,
    CoopShareTransaction,
    Member,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    SubscriptionFactory,
    MemberFactory,
    CoopShareTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestGetPendingChangesByMember(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_getPendingChangesByMember_default_groupsEachKindByMember(self):
        member = MemberFactory.create()
        creation = SubscriptionFactory.create(
            member=member, cancellation_ts=None, admin_confirmed=None
        )
        cancellation = SubscriptionFactory.create(
            member=member,
            cancellation_ts=timezone.now(),
            cancellation_admin_confirmed=None,
            admin_confirmed=timezone.now(),
        )
        deletion = self._create_deletion_log_entry(member=member)
        share_purchase = CoopShareTransactionFactory.create(
            member=member,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            admin_confirmed=None,
        )
        contribution = SolidarityContributionFactory.create(
            member=member, admin_confirmed=None
        )
        other_member_creation = SubscriptionFactory.create(
            cancellation_ts=None, admin_confirmed=None
        )

        result = UnconfirmedChangesProvider.get_pending_changes_by_member(
            member_ids=None
        )

        self.assertEqual({member.id, other_member_creation.member_id}, result.keys())
        pending_changes = result[member.id]
        self.assertEqual(member, pending_changes.member)
        self.assertEqual([creation], pending_changes.subscription_creations)
        self.assertEqual([cancellation], pending_changes.subscription_cancellations)
        self.assertEqual([deletion], pending_changes.subscription_deletions)
        self.assertEqual([share_purchase], pending_changes.share_purchases)
        self.assertEqual([contribution], pending_changes.solidarity_contributions)
        self.assertEqual(
            [other_member_creation],
            result[other_member_creation.member_id].subscription_creations,
        )

    def test_getPendingChangesByMember_memberIdsGiven_onlyReturnsGivenMembers(self):
        selected_member = MemberFactory.create()
        SubscriptionFactory.create(
            member=selected_member, cancellation_ts=None, admin_confirmed=None
        )
        self._create_deletion_log_entry(member=selected_member)
        other_member = MemberFactory.create()
        SubscriptionFactory.create(
            member=other_member, cancellation_ts=None, admin_confirmed=None
        )
        SubscriptionFactory.create(
            member=other_member,
            cancellation_ts=timezone.now(),
            cancellation_admin_confirmed=None,
        )
        self._create_deletion_log_entry(member=other_member)
        CoopShareTransactionFactory.create(
            member=other_member,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            admin_confirmed=None,
        )
        SolidarityContributionFactory.create(member=other_member, admin_confirmed=None)

        result = UnconfirmedChangesProvider.get_pending_changes_by_member(
            member_ids={selected_member.id}
        )

        self.assertEqual({selected_member.id}, result.keys())

    def test_getPendingChangesByMember_allItemsConfirmed_memberAbsent(self):
        member = MemberFactory.create()
        SubscriptionFactory.create(
            member=member, cancellation_ts=None, admin_confirmed=timezone.now()
        )
        SubscriptionFactory.create(
            member=member,
            cancellation_ts=timezone.now(),
            cancellation_admin_confirmed=timezone.now(),
        )
        SubscriptionChangeLogEntry.objects.create(
            change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
            subscriptions="test",
            admin_confirmed=timezone.now(),
            user=member,
        )
        CoopShareTransactionFactory.create(
            member=member,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            admin_confirmed=timezone.now(),
        )
        SolidarityContributionFactory.create(
            member=member, admin_confirmed=timezone.now()
        )

        result = UnconfirmedChangesProvider.get_pending_changes_by_member(
            member_ids=None
        )

        self.assertEqual({}, result)

    def test_getPendingChangesByMember_cancelledSubscriptionWithUnconfirmedCreation_onlyListedAsCancellation(
        self,
    ):
        subscription = SubscriptionFactory.create(
            admin_confirmed=None,
            cancellation_ts=timezone.now(),
            cancellation_admin_confirmed=None,
        )

        result = UnconfirmedChangesProvider.get_pending_changes_by_member(
            member_ids=None
        )

        pending_changes = result[subscription.member_id]
        self.assertEqual([subscription], pending_changes.subscription_cancellations)
        self.assertEqual([], pending_changes.subscription_creations)

    @staticmethod
    def _create_deletion_log_entry(member: Member) -> SubscriptionChangeLogEntry:
        return SubscriptionChangeLogEntry.objects.create(
            change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
            subscriptions="test",
            admin_confirmed=None,
            user=member,
        )
