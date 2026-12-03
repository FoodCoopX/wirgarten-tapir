import datetime
from decimal import Decimal
from unittest.mock import patch, Mock

from django.urls import reverse
from rest_framework import status

from tapir.coop.models import CoopSharesRevokedLogEntry
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)
from tapir.solidarity_contribution.models import (
    SolidarityContribution,
    SolidarityContributionChangedLogEntry,
)
from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.models import SubscriptionsRevokedLogEntry
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.models import (
    Subscription,
    CoopShareTransaction,
    WaitingListEntry,
    Payment,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    SubscriptionFactory,
    MemberFactory,
    CoopShareTransactionFactory,
    PaymentFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone
from tapir.wirgarten.utils import get_now, format_subscription_list_html


class TestRevokeChangesAPIView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self.now = mock_timezone(self, datetime.datetime(year=2024, month=6, day=1))

    def test_post_loggedInAsNormalUser_returns403(self):
        actor = MemberFactory.create(is_superuser=False)
        self.client.force_login(actor)

        subscription = SubscriptionFactory.create()

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids={subscription.id}&coop_share_purchase_ids="
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_post_subscriptionIdAlreadyConfirmed_returns404(self):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        subscription = SubscriptionFactory.create(
            admin_confirmed=get_now(),
            start_date=self.now.date() + datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids={subscription.id}&coop_share_purchase_ids="
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_post_shareTransactionIdAlreadyConfirmed_returns404(self):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        transaction = CoopShareTransactionFactory.create(
            admin_confirmed=get_now(),
            valid_at=self.now.date() + datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = (
            f"{url}?subscription_creation_ids=&coop_share_purchase_ids={transaction.id}"
        )
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_post_subscriptionIdAlreadyStarted_returns404(self):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        subscription = SubscriptionFactory.create(
            admin_confirmed=None,
            start_date=self.now.date() - datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids={subscription.id}&coop_share_purchase_ids="
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_post_shareTransactionIdAlreadyValid_returns404(self):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        transaction = CoopShareTransactionFactory.create(
            admin_confirmed=get_now(),
            valid_at=self.now.date() - datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = (
            f"{url}?subscription_creation_ids=&coop_share_purchase_ids={transaction.id}"
        )
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_putOnWaitingList_deleteSubscriptionAndTransactionAndCreateWaitingListEntry(
        self, mock_fire_action: Mock
    ):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        member = MemberFactory.create(phone_number="017726254538")
        subscription_1 = SubscriptionFactory.create(
            admin_confirmed=None,
            member=member,
            quantity=2,
            start_date=self.now.date() + datetime.timedelta(days=1),
        )
        subscription_2 = SubscriptionFactory.create(
            admin_confirmed=None,
            member=member,
            quantity=3,
            start_date=self.now.date() + datetime.timedelta(days=1),
        )
        subscription_other_member = SubscriptionFactory.create(
            admin_confirmed=None,
            start_date=self.now.date() + datetime.timedelta(days=1),
        )
        transaction = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            member=member,
            quantity=7,
            valid_at=self.now.date() + datetime.timedelta(days=1),
        )
        transaction_other_member = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            valid_at=self.now.date() + datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids={subscription_1.id}&subscription_creation_ids={subscription_2.id}&coop_share_purchase_ids={transaction.id}&put_on_waiting_list=true"
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_200_OK)

        subscription_ids = Subscription.objects.values_list("id", flat=True)
        self.assertIn(subscription_other_member.id, subscription_ids)
        self.assertNotIn(subscription_1, subscription_ids)
        self.assertNotIn(subscription_2, subscription_ids)

        transaction_ids = CoopShareTransaction.objects.values_list("id", flat=True)
        self.assertIn(transaction_other_member.id, transaction_ids)
        self.assertNotIn(transaction, transaction_ids)

        waiting_list_entry = WaitingListEntry.objects.prefetch_related(
            "product_wishes"
        ).first()
        self.assertIsNotNone(waiting_list_entry)
        self.assertEqual(member.id, waiting_list_entry.member_id)
        self.assertEqual(7, waiting_list_entry.number_of_coop_shares)

        product_wishes = waiting_list_entry.product_wishes.all()
        self.assertEqual(2, len(product_wishes))
        wish_first_subscription = product_wishes.get(
            product_id=subscription_1.product_id
        )
        self.assertEqual(2, wish_first_subscription.quantity)
        wish_second_subscription = product_wishes.get(
            product_id=subscription_2.product_id
        )
        self.assertEqual(3, wish_second_subscription.quantity)

        mock_fire_action.assert_not_called()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_dontPutOnWaitingList_deleteSubscriptionAndTransactionAndSendMailToMembers(
        self, mock_fire_action: Mock
    ):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        member = MemberFactory.create(phone_number="017726254538")
        subscription_1 = SubscriptionFactory.create(
            admin_confirmed=None,
            member=member,
            quantity=2,
            product__name="P1",
            start_date=self.now.date() + datetime.timedelta(days=1),
        )
        subscription_2 = SubscriptionFactory.create(
            admin_confirmed=None,
            member=member,
            quantity=3,
            product__name="P2",
            start_date=self.now.date() + datetime.timedelta(days=1),
        )
        subscription_other_member = SubscriptionFactory.create(
            admin_confirmed=None,
            start_date=self.now.date() + datetime.timedelta(days=1),
        )
        transaction = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            member=member,
            quantity=7,
            valid_at=self.now.date() + datetime.timedelta(days=1),
        )
        transaction_other_member = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            valid_at=self.now.date() + datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids={subscription_1.id}&subscription_creation_ids={subscription_2.id}&coop_share_purchase_ids={transaction.id}&put_on_waiting_list=false"
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_200_OK)

        subscription_ids = Subscription.objects.values_list("id", flat=True)
        self.assertIn(subscription_other_member.id, subscription_ids)
        self.assertNotIn(subscription_1, subscription_ids)
        self.assertNotIn(subscription_2, subscription_ids)

        transaction_ids = CoopShareTransaction.objects.values_list("id", flat=True)
        self.assertIn(transaction_other_member.id, transaction_ids)
        self.assertNotIn(transaction, transaction_ids)

        self.assertEqual(0, WaitingListEntry.objects.count())

        mock_fire_action.assert_called_once()
        call = mock_fire_action.call_args_list[0]
        transactional_trigger_data: TransactionalTriggerData = call.args[0]
        self.assertEqual(transactional_trigger_data.key, Events.ORDER_REVOKED)
        self.assertIn(
            transactional_trigger_data.recipient_id_in_base_queryset,
            [member.id],
        )
        self.assertEqual(
            7, transactional_trigger_data.token_data["number_of_coop_shares"]
        )
        self.assertIn(
            "2 × P1",
            transactional_trigger_data.token_data["contract_list"],
        )
        self.assertIn(
            "3 × P2",
            transactional_trigger_data.token_data["contract_list"],
        )

    def test_post_default_createsLogEntries(self):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        member = MemberFactory.create()
        subscription_1 = SubscriptionFactory.create(
            admin_confirmed=None,
            member=member,
            quantity=2,
            product__name="P1",
            start_date=self.now.date() + datetime.timedelta(days=1),
        )
        subscription_2 = SubscriptionFactory.create(
            admin_confirmed=None,
            member=member,
            quantity=3,
            product__name="P2",
            start_date=self.now.date() + datetime.timedelta(days=1),
        )

        transaction = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            member=member,
            quantity=7,
            valid_at=self.now.date() + datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids={subscription_1.id}&subscription_creation_ids={subscription_2.id}&coop_share_purchase_ids={transaction.id}&put_on_waiting_list=false"
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_200_OK)

        self.assertEqual(1, SubscriptionsRevokedLogEntry.objects.count())
        subscriptions_log_entry = SubscriptionsRevokedLogEntry.objects.get()
        self.assertEqual(member.id, subscriptions_log_entry.user_id)
        self.assertEqual(
            format_subscription_list_html([subscription_1, subscription_2]),
            subscriptions_log_entry.subscriptions,
        )

        self.assertEqual(1, CoopSharesRevokedLogEntry.objects.count())
        transactions_log_entry = CoopSharesRevokedLogEntry.objects.get()
        self.assertEqual(member.id, transactions_log_entry.user_id)
        self.assertEqual(
            CoopSharesRevokedLogEntry.format_coop_share_transactions([transaction]),
            transactions_log_entry.coop_share_transactions,
        )

    def test_post_default_deletesUnexportedPaymentsOfRevokedTransactions(self):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        transaction = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            valid_at=self.now.date() + datetime.timedelta(days=1),
        )
        transaction_other_member = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            valid_at=self.now.date() + datetime.timedelta(days=1),
        )
        unexported_payment = PaymentFactory.create(
            coop_share_transaction=transaction, transaction=None, status="DUE"
        )
        exported_payment = PaymentFactory.create(coop_share_transaction=transaction)
        payment_other_member = PaymentFactory.create(
            coop_share_transaction=transaction_other_member,
            transaction=None,
            status="DUE",
        )

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids=&coop_share_purchase_ids={transaction.id}&put_on_waiting_list=false"
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_200_OK)
        payment_ids = Payment.objects.values_list("id", flat=True)
        self.assertNotIn(unexported_payment.id, payment_ids)
        self.assertIn(exported_payment.id, payment_ids)
        self.assertIn(payment_other_member.id, payment_ids)

    def test_post_solidarityContributionAlreadyConfirmed_returns404(self):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        contribution = SolidarityContributionFactory.create(
            admin_confirmed=get_now(),
            start_date=self.now.date() + datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids=&coop_share_purchase_ids=&solidarity_contribution_ids={contribution.id}"
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)
        self.assertTrue(
            SolidarityContribution.objects.filter(id=contribution.id).exists()
        )

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_onlySolidarityContributionRevoked_deletesContributionLogsChangeToZeroAndSendsMail(
        self, mock_fire_action: Mock
    ):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        contribution = SolidarityContributionFactory.create(
            admin_confirmed=None,
            amount=12,
            start_date=datetime.date(year=2024, month=7, day=1),
        )
        contribution_other_member = SolidarityContributionFactory.create(
            admin_confirmed=None,
            start_date=self.now.date() + datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids=&coop_share_purchase_ids=&solidarity_contribution_ids={contribution.id}&put_on_waiting_list=false"
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_200_OK)
        contribution_ids = SolidarityContribution.objects.values_list("id", flat=True)
        self.assertNotIn(contribution.id, contribution_ids)
        self.assertIn(contribution_other_member.id, contribution_ids)

        log_entry = SolidarityContributionChangedLogEntry.objects.get()
        self.assertEqual(contribution.member_id, log_entry.user_id)
        self.assertEqual(Decimal(12), log_entry.old_contribution_amount)
        self.assertEqual(Decimal(0), log_entry.new_contribution_amount)

        mock_fire_action.assert_called_once()
        transactional_trigger_data: TransactionalTriggerData = (
            mock_fire_action.call_args.args[0]
        )
        self.assertEqual(Events.ORDER_REVOKED, transactional_trigger_data.key)
        self.assertEqual(
            contribution.member_id,
            transactional_trigger_data.recipient_id_in_base_queryset,
        )
        self.assertEqual(
            "12,00",
            transactional_trigger_data.token_data["solidarity_contribution_amount"],
        )
        self.assertEqual(
            "01.07.2024",
            transactional_trigger_data.token_data["solidarity_contribution_start_date"],
        )

    def test_post_putOnWaitingListWithOnlySolidarityContribution_noWaitingListEntryCreated(
        self,
    ):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        contribution = SolidarityContributionFactory.create(
            admin_confirmed=None,
            start_date=self.now.date() + datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids=&coop_share_purchase_ids=&solidarity_contribution_ids={contribution.id}&put_on_waiting_list=true"
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertFalse(SolidarityContribution.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())

    def test_post_putOnWaitingListWithSeveralMembers_createsOneWaitingListEntryPerMember(
        self,
    ):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)

        member_1 = MemberFactory.create(phone_number="017726254538")
        member_2 = MemberFactory.create(phone_number="017726254539")
        subscription_1 = SubscriptionFactory.create(
            admin_confirmed=None,
            member=member_1,
            quantity=2,
            start_date=self.now.date() + datetime.timedelta(days=1),
        )
        subscription_2 = SubscriptionFactory.create(
            admin_confirmed=None,
            member=member_2,
            quantity=3,
            start_date=self.now.date() + datetime.timedelta(days=1),
        )
        transaction_1 = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            member=member_1,
            quantity=4,
            valid_at=self.now.date() + datetime.timedelta(days=1),
        )
        transaction_2 = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            member=member_2,
            quantity=6,
            valid_at=self.now.date() + datetime.timedelta(days=1),
        )

        url = reverse("subscriptions:revoke_changes")
        url = f"{url}?subscription_creation_ids={subscription_1.id}&subscription_creation_ids={subscription_2.id}&coop_share_purchase_ids={transaction_1.id}&coop_share_purchase_ids={transaction_2.id}&put_on_waiting_list=true"
        response = self.client.post(url)

        self.assertStatusCode(response, status.HTTP_200_OK)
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
