import datetime
from decimal import Decimal
from unittest.mock import patch, MagicMock

from tapir.coop.models import CoopSharesRevokedLogEntry
from tapir.solidarity_contribution.models import (
    SolidarityContribution,
    SolidarityContributionChangedLogEntry,
)
from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.models import SubscriptionsRevokedLogEntry
from tapir.subscriptions.services.pending_changes_decision_mail_sender import (
    PendingChangesDecisionMailSender,
)
from tapir.subscriptions.services.pending_changes_decision_manager import (
    PendingChangesDecisionManager,
)
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    UnconfirmedChangesProvider,
    MemberPendingChanges,
)
from tapir.wirgarten.models import (
    Member,
    Subscription,
    CoopShareTransaction,
    WaitingListEntry,
    Payment,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    SubscriptionFactory,
    CoopShareTransactionFactory,
    PaymentFactory,
    NOW,
    TODAY,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone
from tapir.wirgarten.utils import format_subscription_list_html


@patch.object(PendingChangesDecisionMailSender, "send_revocation_mails", autospec=True)
class TestRevoke(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self.now = mock_timezone(self, NOW)
        self.actor = MemberFactory.create(is_superuser=True)

    def test_revoke_notPutOnWaitingList_deletesItemsCreatesLogEntriesAndSendsMails(
        self, mock_send_revocation_mails: MagicMock
    ):
        member = MemberFactory.create()
        subscription_1 = self._create_subscription(member=member, quantity=2)
        subscription_2 = self._create_subscription(member=member, quantity=3)
        share_purchase = self._create_share_purchase(member=member, quantity=7)
        other_subscription = self._create_subscription(
            member=MemberFactory.create(), quantity=1
        )
        pending_changes = self._get_pending_changes(member=member)

        PendingChangesDecisionManager.revoke(
            pending_changes=[pending_changes],
            put_on_waiting_list=False,
            actor=self.actor,
            cache={},
        )

        self.assertEqual(
            [other_subscription.id],
            list(Subscription.objects.values_list("id", flat=True)),
        )
        self.assertFalse(CoopShareTransaction.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())

        subscriptions_log_entry = SubscriptionsRevokedLogEntry.objects.get()
        self.assertEqual(member.id, subscriptions_log_entry.user_id)
        self.assertEqual(self.actor.id, subscriptions_log_entry.actor_id)
        self.assertEqual(
            format_subscription_list_html([subscription_1, subscription_2]),
            subscriptions_log_entry.subscriptions,
        )
        shares_log_entry = CoopSharesRevokedLogEntry.objects.get()
        self.assertEqual(member.id, shares_log_entry.user_id)
        self.assertEqual(
            CoopSharesRevokedLogEntry.format_coop_share_transactions([share_purchase]),
            shares_log_entry.coop_share_transactions,
        )

        mock_send_revocation_mails.assert_called_once()
        call_kwargs = mock_send_revocation_mails.call_args.kwargs
        self.assertCountEqual(
            [subscription_1.id, subscription_2.id],
            [subscription.id for subscription in call_kwargs["subscriptions"]],
        )
        self.assertEqual([share_purchase], call_kwargs["share_transactions"])
        self.assertEqual([], call_kwargs["solidarity_contributions"])

    def test_revoke_default_deletesOnlyUnexportedPaymentsOfRevokedSharePurchases(
        self, _: MagicMock
    ):
        member = MemberFactory.create()
        share_purchase = self._create_share_purchase(member=member, quantity=1)
        other_share_purchase = self._create_share_purchase(
            member=MemberFactory.create(), quantity=1
        )
        unexported_payment = PaymentFactory.create(
            coop_share_transaction=share_purchase, transaction=None, status="DUE"
        )
        exported_payment = PaymentFactory.create(coop_share_transaction=share_purchase)
        other_payment = PaymentFactory.create(
            coop_share_transaction=other_share_purchase,
            transaction=None,
            status="DUE",
        )

        PendingChangesDecisionManager.revoke(
            pending_changes=[self._get_pending_changes(member=member)],
            put_on_waiting_list=False,
            actor=self.actor,
            cache={},
        )

        payment_ids = Payment.objects.values_list("id", flat=True)
        self.assertNotIn(unexported_payment.id, payment_ids)
        self.assertIn(exported_payment.id, payment_ids)
        self.assertIn(other_payment.id, payment_ids)

    def test_revoke_putOnWaitingList_createsOneWaitingListEntryPerMemberAndSendsNoMail(
        self, mock_send_revocation_mails: MagicMock
    ):
        member_1 = MemberFactory.create(phone_number="017726254538")
        member_2 = MemberFactory.create(phone_number="017726254539")
        subscription_1 = self._create_subscription(member=member_1, quantity=2)
        subscription_2 = self._create_subscription(member=member_2, quantity=3)
        self._create_share_purchase(member=member_1, quantity=4)
        self._create_share_purchase(member=member_2, quantity=6)

        PendingChangesDecisionManager.revoke(
            pending_changes=[
                self._get_pending_changes(member=member_1),
                self._get_pending_changes(member=member_2),
            ],
            put_on_waiting_list=True,
            actor=self.actor,
            cache={},
        )

        self.assertEqual(2, WaitingListEntry.objects.count())
        entry_1 = WaitingListEntry.objects.get(member=member_1)
        self.assertEqual(4, entry_1.number_of_coop_shares)
        self.assertEqual(
            [(subscription_1.product_id, 2)],
            [(wish.product_id, wish.quantity) for wish in entry_1.product_wishes.all()],
        )
        entry_2 = WaitingListEntry.objects.get(member=member_2)
        self.assertEqual(6, entry_2.number_of_coop_shares)
        self.assertEqual(
            [(subscription_2.product_id, 3)],
            [(wish.product_id, wish.quantity) for wish in entry_2.product_wishes.all()],
        )
        mock_send_revocation_mails.assert_not_called()

    def test_revoke_onlySolidarityContribution_deletesContributionLogsChangeToZeroAndSendsMail(
        self, mock_send_revocation_mails: MagicMock
    ):
        member = MemberFactory.create()
        contribution = SolidarityContributionFactory.create(
            member=member,
            admin_confirmed=None,
            amount=12,
            start_date=TODAY + datetime.timedelta(days=30),
        )
        other_contribution = SolidarityContributionFactory.create(
            admin_confirmed=None, start_date=TODAY + datetime.timedelta(days=30)
        )

        PendingChangesDecisionManager.revoke(
            pending_changes=[self._get_pending_changes(member=member)],
            put_on_waiting_list=False,
            actor=self.actor,
            cache={},
        )

        self.assertEqual(
            [other_contribution.id],
            list(SolidarityContribution.objects.values_list("id", flat=True)),
        )
        log_entry = SolidarityContributionChangedLogEntry.objects.get()
        self.assertEqual(member.id, log_entry.user_id)
        self.assertEqual(Decimal(12), log_entry.old_contribution_amount)
        self.assertEqual(Decimal(0), log_entry.new_contribution_amount)
        mock_send_revocation_mails.assert_called_once_with(
            subscriptions=[],
            share_transactions=[],
            solidarity_contributions=[contribution],
        )

    def test_revoke_putOnWaitingListWithOnlySolidarityContribution_createsNoWaitingListEntry(
        self, _: MagicMock
    ):
        member = MemberFactory.create()
        SolidarityContributionFactory.create(
            member=member,
            admin_confirmed=None,
            start_date=TODAY + datetime.timedelta(days=30),
        )

        PendingChangesDecisionManager.revoke(
            pending_changes=[self._get_pending_changes(member=member)],
            put_on_waiting_list=True,
            actor=self.actor,
            cache={},
        )

        self.assertFalse(SolidarityContribution.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())

    @staticmethod
    def _create_subscription(member: Member, quantity: int) -> Subscription:
        return SubscriptionFactory.create(
            member=member,
            admin_confirmed=None,
            quantity=quantity,
            start_date=TODAY + datetime.timedelta(days=30),
            end_date=TODAY + datetime.timedelta(days=395),
        )

    @staticmethod
    def _create_share_purchase(member: Member, quantity: int) -> CoopShareTransaction:
        return CoopShareTransactionFactory.create(
            member=member,
            admin_confirmed=None,
            quantity=quantity,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            valid_at=TODAY + datetime.timedelta(days=30),
        )

    @staticmethod
    def _get_pending_changes(member: Member) -> MemberPendingChanges:
        return UnconfirmedChangesProvider.get_pending_changes_by_member(
            member_ids={member.id}
        )[member.id]
