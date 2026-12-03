from unittest.mock import patch, Mock

from django.urls import reverse
from rest_framework import status

from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.services.pending_changes_decision_mail_sender import (
    PendingChangesDecisionMailSender,
)
from tapir.wirgarten.models import Subscription, SubscriptionChangeLogEntry
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    SubscriptionFactory,
    NOW,
    CoopShareTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestConfirmSubscriptionChangesView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self.now = mock_timezone(self, NOW)

    def test_post_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self._call_view_with_post_data()

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_post_someCancelledSubscriptionIdsDontExist_returns404AndDontConfirmAnything(
        self,
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        subscription_1 = SubscriptionFactory.create(cancellation_ts=self.now)
        subscription_2 = SubscriptionFactory.create(
            cancellation_ts=self.now, cancellation_admin_confirmed=self.now
        )

        response = self._call_view_with_post_data(
            confirm_cancellation_ids=[subscription_1.id, subscription_2.id]
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)
        subscription_1.refresh_from_db()
        self.assertIsNone(subscription_1.cancellation_admin_confirmed)

    def test_post_someCreatedSubscriptionIdsDontExist_returns404AndDontConfirmAnything(
        self,
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        subscription_1 = SubscriptionFactory.create(cancellation_ts=self.now)
        subscription_2 = SubscriptionFactory.create(admin_confirmed=self.now)

        response = self._call_view_with_post_data(
            confirm_cancellation_ids=[subscription_1.id],
            confirm_creation_ids=[subscription_2.id],
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)
        self.assertFalse(
            Subscription.objects.filter(
                cancellation_admin_confirmed__isnull=False
            ).exists()
        )

    def test_post_someCoopPurchaseIdsDontExist_returns404AndDontConfirmAnything(
        self,
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        subscription = SubscriptionFactory.create(admin_confirmed=None)
        purchase = CoopShareTransactionFactory.create(admin_confirmed=self.now)

        response = self._call_view_with_post_data(
            confirm_creation_ids=[subscription.id], confirm_purchase_ids=[purchase.id]
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)
        self.assertFalse(
            Subscription.objects.filter(
                cancellation_admin_confirmed__isnull=False
            ).exists()
        )

    def test_post_someDeletionIdsDontExist_returns404AndDontConfirmAnything(
        self,
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        subscription = SubscriptionFactory.create(admin_confirmed=None)
        deletion = SubscriptionChangeLogEntry.objects.create(
            change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
            subscriptions="test",
            admin_confirmed=self.now,
            user=MemberFactory.create(),
        )

        response = self._call_view_with_post_data(
            confirm_creation_ids=[subscription.id], confirm_deletion_ids=[deletion.id]
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)
        self.assertFalse(
            Subscription.objects.filter(
                cancellation_admin_confirmed__isnull=False
            ).exists()
        )

    @patch.object(
        PendingChangesDecisionMailSender,
        "send_confirmation_mail_if_necessary",
        autospec=True,
    )
    def test_post_default_confirmSelectionAndSendConfirmationMails(
        self, mock_send_confirmation_mail_if_necessary: Mock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        subscription_1 = SubscriptionFactory.create(
            cancellation_ts=self.now, admin_confirmed=self.now
        )
        subscription_2 = SubscriptionFactory.create()
        purchase = CoopShareTransactionFactory.create(admin_confirmed=None)
        deletion = SubscriptionChangeLogEntry.objects.create(
            change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
            subscriptions="test",
            admin_confirmed=None,
            user=MemberFactory.create(),
        )
        contribution = SolidarityContributionFactory.create(admin_confirmed=None)

        response = self._call_view_with_post_data(
            confirm_cancellation_ids=[subscription_1.id],
            confirm_creation_ids=[subscription_2.id],
            confirm_purchase_ids=[purchase.id],
            confirm_deletion_ids=[deletion.id],
            confirm_solidarity_contribution_ids=[contribution.id],
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        subscription_1.refresh_from_db()
        self.assertEqual(self.now, subscription_1.cancellation_admin_confirmed)
        subscription_2.refresh_from_db()
        self.assertEqual(self.now, subscription_2.admin_confirmed)
        purchase.refresh_from_db()
        self.assertEqual(self.now, purchase.admin_confirmed)
        deletion.refresh_from_db()
        self.assertEqual(self.now, deletion.admin_confirmed)
        contribution.refresh_from_db()
        self.assertEqual(self.now, contribution.admin_confirmed)

        mock_send_confirmation_mail_if_necessary.assert_called_once_with(
            confirm_creation_ids=[subscription_2.id], confirm_purchase_ids=[purchase.id]
        )

    def _call_view_with_post_data(
        self,
        confirm_cancellation_ids: list[str] = None,
        confirm_creation_ids: list[str] = None,
        confirm_purchase_ids: list[str] = None,
        confirm_deletion_ids: list[int] = None,
        confirm_solidarity_contribution_ids: list[str] = None,
    ):
        post_data = {
            "confirm_cancellation_ids": confirm_cancellation_ids or [],
            "confirm_creation_ids": confirm_creation_ids or [],
            "confirm_purchase_ids": confirm_purchase_ids or [],
            "confirm_deletion_ids": confirm_deletion_ids or [],
            "confirm_solidarity_contribution_ids": confirm_solidarity_contribution_ids
            or [],
        }

        url = reverse("subscriptions:confirm_subscription_changes")
        return self.client.post(url, data=post_data, content_type="application/json")
