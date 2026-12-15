from unittest.mock import patch, MagicMock

from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.services.pending_changes_decision_mail_sender import (
    PendingChangesDecisionMailSender,
)
from tapir.subscriptions.services.pending_changes_decision_manager import (
    PendingChangesDecisionManager,
)
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    UnconfirmedChangesProvider,
)
from tapir.wirgarten.models import (
    SubscriptionChangeLogEntry,
    CoopShareTransaction,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    SubscriptionFactory,
    NOW,
    CoopShareTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


@patch.object(
    PendingChangesDecisionMailSender, "send_confirmation_mails", autospec=True
)
class TestConfirm(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self.now = mock_timezone(self, NOW)

    def test_confirm_default_confirmsAllKindsAndSendsMailForNonAutoConfirmedItems(
        self, mock_send_confirmation_mails: MagicMock
    ):
        member = MemberFactory.create()
        creation = SubscriptionFactory.create(member=member, admin_confirmed=None)
        auto_confirmed_creation = SubscriptionFactory.create(
            member=member, admin_confirmed=None, auto_confirmed=self.now
        )
        cancellation = SubscriptionFactory.create(
            member=member,
            admin_confirmed=self.now,
            cancellation_ts=self.now,
            cancellation_admin_confirmed=None,
        )
        deletion = SubscriptionChangeLogEntry.objects.create(
            change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
            subscriptions="test",
            admin_confirmed=None,
            user=member,
        )
        share_purchase = CoopShareTransactionFactory.create(
            member=member,
            admin_confirmed=None,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
        )
        auto_confirmed_share_purchase = CoopShareTransactionFactory.create(
            member=member,
            admin_confirmed=None,
            auto_confirmed=self.now,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
        )
        contribution = SolidarityContributionFactory.create(
            member=member, admin_confirmed=None
        )
        auto_confirmed_contribution = SolidarityContributionFactory.create(
            member=member, admin_confirmed=None, auto_confirmed=self.now
        )
        other_creation = SubscriptionFactory.create(admin_confirmed=None)
        pending_changes = UnconfirmedChangesProvider.get_pending_changes_by_member(
            member_ids={member.id}
        )[member.id]

        PendingChangesDecisionManager.confirm(
            pending_changes=[pending_changes], cache={}
        )

        for obj in [
            creation,
            auto_confirmed_creation,
            deletion,
            share_purchase,
            auto_confirmed_share_purchase,
            contribution,
            auto_confirmed_contribution,
        ]:
            obj.refresh_from_db()
            self.assertEqual(self.now, obj.admin_confirmed)
        cancellation.refresh_from_db()
        self.assertEqual(self.now, cancellation.cancellation_admin_confirmed)
        other_creation.refresh_from_db()
        self.assertIsNone(other_creation.admin_confirmed)

        mock_send_confirmation_mails.assert_called_once_with(
            subscriptions=[creation],
            share_transactions=[share_purchase],
            solidarity_contributions=[contribution],
        )
