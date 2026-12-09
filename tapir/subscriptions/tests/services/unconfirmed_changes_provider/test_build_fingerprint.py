import datetime

from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    UnconfirmedChangesProvider,
    MemberPendingChanges,
)
from tapir.wirgarten.models import SubscriptionChangeLogEntry
from tapir.wirgarten.tests.factories import (
    SubscriptionFactory,
    MemberFactory,
    CoopShareTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest

UPDATED_AT = datetime.datetime(year=2026, month=3, day=4, tzinfo=datetime.UTC)


class TestBuildFingerprint(TapirUnitTest):
    def test_buildFingerprint_sameItems_returnsSameFingerprint(self):
        changes = self._build_pending_changes()
        same_changes = MemberPendingChanges(
            member=changes.member,
            subscription_creations=list(changes.subscription_creations),
            subscription_cancellations=list(changes.subscription_cancellations),
            subscription_deletions=list(changes.subscription_deletions),
            share_purchases=list(changes.share_purchases),
            solidarity_contributions=list(changes.solidarity_contributions),
        )

        self.assertEqual(
            UnconfirmedChangesProvider.build_fingerprint(changes),
            UnconfirmedChangesProvider.build_fingerprint(same_changes),
        )

    def test_buildFingerprint_differentListOrder_returnsSameFingerprint(self):
        changes = self._build_pending_changes()
        fingerprint_before = UnconfirmedChangesProvider.build_fingerprint(changes)
        changes.subscription_creations.append(
            SubscriptionFactory.build(updated_at=UPDATED_AT)
        )
        fingerprint_in_order = UnconfirmedChangesProvider.build_fingerprint(changes)

        changes.subscription_creations.reverse()

        self.assertNotEqual(fingerprint_before, fingerprint_in_order)
        self.assertEqual(
            fingerprint_in_order,
            UnconfirmedChangesProvider.build_fingerprint(changes),
        )

    def test_buildFingerprint_itemAdded_returnsDifferentFingerprint(self):
        changes = self._build_pending_changes()
        fingerprint_before = UnconfirmedChangesProvider.build_fingerprint(changes)

        changes.share_purchases.append(
            CoopShareTransactionFactory.build(updated_at=UPDATED_AT)
        )

        self.assertNotEqual(
            fingerprint_before, UnconfirmedChangesProvider.build_fingerprint(changes)
        )

    def test_buildFingerprint_itemRemoved_returnsDifferentFingerprint(self):
        changes = self._build_pending_changes()
        fingerprint_before = UnconfirmedChangesProvider.build_fingerprint(changes)

        changes.subscription_deletions.clear()

        self.assertNotEqual(
            fingerprint_before, UnconfirmedChangesProvider.build_fingerprint(changes)
        )

    def test_buildFingerprint_updatedAtChanged_returnsDifferentFingerprint(self):
        changes = self._build_pending_changes()
        fingerprint_before = UnconfirmedChangesProvider.build_fingerprint(changes)

        changes.solidarity_contributions[0].updated_at = (
            UPDATED_AT + datetime.timedelta(seconds=1)
        )

        self.assertNotEqual(
            fingerprint_before, UnconfirmedChangesProvider.build_fingerprint(changes)
        )

    @staticmethod
    def _build_pending_changes() -> MemberPendingChanges:
        return MemberPendingChanges(
            member=MemberFactory.build(),
            subscription_creations=[SubscriptionFactory.build(updated_at=UPDATED_AT)],
            subscription_cancellations=[
                SubscriptionFactory.build(updated_at=UPDATED_AT)
            ],
            subscription_deletions=[SubscriptionChangeLogEntry(id=1)],
            share_purchases=[CoopShareTransactionFactory.build(updated_at=UPDATED_AT)],
            solidarity_contributions=[
                SolidarityContributionFactory.build(updated_at=UPDATED_AT)
            ],
        )
