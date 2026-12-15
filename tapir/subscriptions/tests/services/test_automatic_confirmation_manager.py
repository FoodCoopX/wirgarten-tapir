import datetime
from decimal import Decimal
from unittest.mock import patch, Mock

from tapir.mail.services.shortcuts import make_timezone_aware
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)

from tapir.configuration.models import TapirParameter
from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.services.automatic_confirmation_manager import (
    AutomaticConfirmationManager,
)
from tapir.subscriptions.services.pending_changes_decision_mail_sender import (
    PendingChangesDecisionMailSender,
)
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.models import CoopShareTransaction
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    SubscriptionFactory,
    CoopShareTransactionFactory,
    MemberFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestAutomaticConfirmationManager(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        # wednesday
        TapirParameter.objects.filter(key=ParameterKeys.DELIVERY_DAY).update(value=2)
        # saturday
        TapirParameter.objects.filter(
            key=ParameterKeys.MEMBER_PICKUP_LOCATION_CHANGE_UNTIL
        ).update(value=5)

    def setUp(self) -> None:
        super().setUp()
        self.now = mock_timezone(self, datetime.datetime(year=2025, month=1, day=17))
        self.yesterday = self.now.date() - datetime.timedelta(days=1)

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_subscriptionsAlreadyConfirmed_confirmationTimestampNotUpdated(
        self, mock_send_confirmation_mails: Mock
    ):
        confirmation_time = make_timezone_aware(
            datetime.datetime(year=2024, month=12, day=25)
        )
        subscription_1 = SubscriptionFactory.create(
            admin_confirmed=confirmation_time, start_date=self.yesterday
        )
        subscription_2 = SubscriptionFactory.create(
            auto_confirmed=confirmation_time, start_date=self.yesterday
        )
        subscription_3 = SubscriptionFactory.create(
            admin_confirmed=confirmation_time,
            auto_confirmed=confirmation_time,
            start_date=self.yesterday,
        )

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=subscription_1, admin_confirmed=confirmation_time, auto_confirmed=None
        )
        self.refresh_object_and_check_timestamps(
            obj=subscription_2, admin_confirmed=None, auto_confirmed=confirmation_time
        )
        self.refresh_object_and_check_timestamps(
            obj=subscription_3,
            admin_confirmed=confirmation_time,
            auto_confirmed=confirmation_time,
        )

        mock_send_confirmation_mails.assert_called_once_with(
            subscriptions=[], share_transactions=[], solidarity_contributions=[]
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_transactionsAlreadyConfirmed_confirmationTimestampNotUpdated(
        self, mock_send_confirmation_mails: Mock
    ):
        confirmation_time = make_timezone_aware(
            datetime.datetime(year=2024, month=12, day=25)
        )
        transaction_1 = CoopShareTransactionFactory.create(
            admin_confirmed=confirmation_time,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            valid_at=self.yesterday,
        )
        transaction_2 = CoopShareTransactionFactory.create(
            auto_confirmed=confirmation_time,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            valid_at=self.yesterday,
        )
        transaction_3 = CoopShareTransactionFactory.create(
            admin_confirmed=confirmation_time,
            auto_confirmed=confirmation_time,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            valid_at=self.yesterday,
        )

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=transaction_1, admin_confirmed=confirmation_time, auto_confirmed=None
        )
        self.refresh_object_and_check_timestamps(
            obj=transaction_2, admin_confirmed=None, auto_confirmed=confirmation_time
        )
        self.refresh_object_and_check_timestamps(
            obj=transaction_3,
            admin_confirmed=confirmation_time,
            auto_confirmed=confirmation_time,
        )

        mock_send_confirmation_mails.assert_called_once_with(
            subscriptions=[], share_transactions=[], solidarity_contributions=[]
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_subscriptionStartsAfterThreshold_confirmationTimestampNotUpdated(
        self, mock_send_confirmation_mails: Mock
    ):
        subscription = SubscriptionFactory.create(
            admin_confirmed=None,
            auto_confirmed=None,
            start_date=datetime.date(year=2025, month=1, day=19),
        )

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=subscription, admin_confirmed=None, auto_confirmed=None
        )

        mock_send_confirmation_mails.assert_called_once_with(
            subscriptions=[], share_transactions=[], solidarity_contributions=[]
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_transactionStartsAfterThreshold_confirmationTimestampNotUpdated(
        self, mock_send_confirmation_mails: Mock
    ):
        transaction = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            auto_confirmed=None,
            valid_at=datetime.date(year=2025, month=1, day=17),
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
        )

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=transaction, admin_confirmed=None, auto_confirmed=None
        )

        mock_send_confirmation_mails.assert_called_once_with(
            subscriptions=[], share_transactions=[], solidarity_contributions=[]
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_subscriptionStartsBeforeThreshold_confirmationTimestampUpdated(
        self, mock_send_confirmation_mails: Mock
    ):
        subscription = SubscriptionFactory.create(
            admin_confirmed=None,
            auto_confirmed=None,
            start_date=datetime.date(year=2025, month=1, day=19),
        )
        # thursday
        TapirParameter.objects.filter(
            key=ParameterKeys.MEMBER_PICKUP_LOCATION_CHANGE_UNTIL
        ).update(value=3)

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=subscription, admin_confirmed=None, auto_confirmed=self.now
        )

        mock_send_confirmation_mails.assert_called_once_with(
            subscriptions=[subscription],
            share_transactions=[],
            solidarity_contributions=[],
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_transactionStartsBeforeThreshold_confirmationTimestampUpdated(
        self, mock_send_confirmation_mails: Mock
    ):
        transaction = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            auto_confirmed=None,
            valid_at=datetime.date(year=2025, month=1, day=19),
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
        )
        # thursday
        TapirParameter.objects.filter(
            key=ParameterKeys.MEMBER_PICKUP_LOCATION_CHANGE_UNTIL
        ).update(value=3)

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=transaction, admin_confirmed=None, auto_confirmed=self.now
        )

        mock_send_confirmation_mails.assert_called_once_with(
            subscriptions=[],
            share_transactions=[transaction],
            solidarity_contributions=[],
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_subscriptionStartsAfterThresholdButInThePast_confirmationTimestampUpdated(
        self, mock_send_confirmation_mails: Mock
    ):
        subscription = SubscriptionFactory.create(
            admin_confirmed=None,
            auto_confirmed=None,
            start_date=datetime.date(year=2025, month=1, day=16),
        )

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=subscription, admin_confirmed=None, auto_confirmed=self.now
        )

        mock_send_confirmation_mails.assert_called_once_with(
            subscriptions=[subscription],
            share_transactions=[],
            solidarity_contributions=[],
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_transactionStartsAfterThresholdButInThePast_confirmationTimestampUpdated(
        self, mock_send_confirmation_mails: Mock
    ):
        transaction = CoopShareTransactionFactory.create(
            admin_confirmed=None,
            auto_confirmed=None,
            valid_at=datetime.date(year=2025, month=1, day=16),
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
        )

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=transaction, admin_confirmed=None, auto_confirmed=self.now
        )

        mock_send_confirmation_mails.assert_called_once_with(
            subscriptions=[],
            share_transactions=[transaction],
            solidarity_contributions=[],
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_contributionsAlreadyConfirmed_confirmationTimestampNotUpdated(
        self, _: Mock
    ):
        confirmation_time = make_timezone_aware(
            datetime.datetime(year=2024, month=12, day=25)
        )
        contribution_1 = SolidarityContributionFactory.create(
            admin_confirmed=confirmation_time, start_date=self.yesterday
        )
        contribution_2 = SolidarityContributionFactory.create(
            admin_confirmed=None,
            auto_confirmed=confirmation_time,
            start_date=self.yesterday,
        )

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=contribution_1, admin_confirmed=confirmation_time, auto_confirmed=None
        )
        self.refresh_object_and_check_timestamps(
            obj=contribution_2, admin_confirmed=None, auto_confirmed=confirmation_time
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_contributionStartsAfterThreshold_confirmationTimestampNotUpdated(
        self, _: Mock
    ):
        contribution = SolidarityContributionFactory.create(
            admin_confirmed=None,
            auto_confirmed=None,
            start_date=datetime.date(year=2025, month=1, day=19),
        )

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=contribution, admin_confirmed=None, auto_confirmed=None
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mails",
        autospec=True,
    )
    def test_confirm_contributionStartsBeforeThreshold_confirmationTimestampUpdated(
        self, mock_send_confirmation_mails: Mock
    ):
        contribution = SolidarityContributionFactory.create(
            admin_confirmed=None,
            auto_confirmed=None,
            start_date=datetime.date(year=2025, month=1, day=19),
        )
        # thursday
        TapirParameter.objects.filter(
            key=ParameterKeys.MEMBER_PICKUP_LOCATION_CHANGE_UNTIL
        ).update(value=3)

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.refresh_object_and_check_timestamps(
            obj=contribution, admin_confirmed=None, auto_confirmed=self.now
        )

        mock_send_confirmation_mails.assert_called_once_with(
            subscriptions=[],
            share_transactions=[],
            solidarity_contributions=[contribution],
        )

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_confirm_default_sendsConfirmationMailWithAllAutoConfirmedItems(
        self, mock_fire_action: Mock
    ):
        member = MemberFactory.create()
        SubscriptionFactory.create(
            member=member,
            admin_confirmed=None,
            auto_confirmed=None,
            start_date=self.yesterday,
            quantity=2,
            product__name="Product 1",
        )
        CoopShareTransactionFactory.create(
            member=member,
            admin_confirmed=None,
            auto_confirmed=None,
            valid_at=self.yesterday,
            quantity=3,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
        )
        SolidarityContributionFactory.create(
            member=member,
            admin_confirmed=None,
            auto_confirmed=None,
            start_date=self.yesterday,
            amount=Decimal("12.50"),
        )

        AutomaticConfirmationManager.auto_confirm_pending_changes_if_necessary()

        self.assert_mail_event_has_been_triggered(
            mock_fire_action=mock_fire_action, key=Events.ORDER_CONFIRMED_BY_ADMIN
        )
        mock_fire_action.assert_called_once()
        trigger_data: TransactionalTriggerData = mock_fire_action.call_args.kwargs[
            "trigger_data"
        ]
        self.assertEqual(member.id, trigger_data.recipient_id_in_base_queryset)
        self.assertIn("2 × Product 1", trigger_data.token_data["contract_list"])
        self.assertEqual(3, trigger_data.token_data["number_of_coop_shares"])
        self.assertEqual(
            "12,50", trigger_data.token_data["solidarity_contribution_amount"]
        )
        self.assertEqual(
            "16.01.2025", trigger_data.token_data["solidarity_contribution_start_date"]
        )

    def refresh_object_and_check_timestamps(self, obj, admin_confirmed, auto_confirmed):
        obj.refresh_from_db()
        self.assertEqual(admin_confirmed, obj.admin_confirmed)
        self.assertEqual(auto_confirmed, obj.auto_confirmed)
