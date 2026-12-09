import datetime

from django.core.exceptions import ValidationError

from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.services.member_changes_selection_validator import (
    MemberChangesSelectionValidator,
)
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    MemberPendingChanges,
)
from tapir.wirgarten.models import SubscriptionChangeLogEntry
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    SubscriptionFactory,
    CoopShareTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest, mock_timezone

TODAY = datetime.date(year=2026, month=6, day=10)
TOMORROW = TODAY + datetime.timedelta(days=1)


class TestValidateRevocable(TapirUnitTest):
    def setUp(self):
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(year=2026, month=6, day=10))

    def test_validateRevocable_onlyFutureRevocableItems_doesNotRaise(self):
        changes = self._build_pending_changes()
        changes.subscription_creations.append(
            SubscriptionFactory.build(start_date=TOMORROW)
        )
        changes.share_purchases.append(
            CoopShareTransactionFactory.build(valid_at=TOMORROW)
        )
        changes.solidarity_contributions.append(
            SolidarityContributionFactory.build(start_date=TOMORROW)
        )

        MemberChangesSelectionValidator.validate_revocable(
            pending_changes=[changes], cache={}
        )

    def test_validateRevocable_pendingCancellation_raises(self):
        changes = self._build_pending_changes()
        changes.subscription_cancellations.append(SubscriptionFactory.build())

        with self.assertRaisesMessage(
            ValidationError,
            "Kündigungen und Vertragsänderungen können nicht widerrufen werden. "
            "Betroffene Mitglieder: Anna Muster #12",
        ):
            MemberChangesSelectionValidator.validate_revocable(
                pending_changes=[changes], cache={}
            )

    def test_validateRevocable_pendingDeletion_raises(self):
        changes = self._build_pending_changes()
        changes.subscription_deletions.append(SubscriptionChangeLogEntry(id=1))

        with self.assertRaisesMessage(
            ValidationError,
            "Kündigungen und Vertragsänderungen können nicht widerrufen werden. "
            "Betroffene Mitglieder: Anna Muster #12",
        ):
            MemberChangesSelectionValidator.validate_revocable(
                pending_changes=[changes], cache={}
            )

    def test_validateRevocable_startedSubscriptionCreation_raises(self):
        changes = self._build_pending_changes()
        changes.subscription_creations.append(
            SubscriptionFactory.build(start_date=TODAY)
        )

        self._assert_raises_started_items_error(changes=changes)

    def test_validateRevocable_startedSharePurchase_raises(self):
        changes = self._build_pending_changes()
        changes.share_purchases.append(
            CoopShareTransactionFactory.build(valid_at=TODAY)
        )

        self._assert_raises_started_items_error(changes=changes)

    def test_validateRevocable_startedSolidarityContribution_raises(self):
        changes = self._build_pending_changes()
        changes.solidarity_contributions.append(
            SolidarityContributionFactory.build(start_date=TODAY)
        )

        self._assert_raises_started_items_error(changes=changes)

    def _assert_raises_started_items_error(self, changes: MemberPendingChanges):
        with self.assertRaisesMessage(
            ValidationError,
            "Nur zukünftige Zeichnungen können widerrufen werden. "
            "Betroffene Mitglieder: Anna Muster #12",
        ):
            MemberChangesSelectionValidator.validate_revocable(
                pending_changes=[changes], cache={}
            )

    @staticmethod
    def _build_pending_changes() -> MemberPendingChanges:
        return MemberPendingChanges(
            member=MemberFactory.build(
                first_name="Anna", last_name="Muster", member_no=12
            )
        )
