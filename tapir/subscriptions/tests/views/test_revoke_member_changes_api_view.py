import datetime
from unittest.mock import patch, MagicMock

from django.urls import reverse
from rest_framework import status

from tapir.accounts.models import TapirUser
from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.services.pending_changes_decision_manager import (
    PendingChangesDecisionManager,
)
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    UnconfirmedChangesProvider,
)
from tapir.wirgarten.models import (
    Member,
    Subscription,
    SubscriptionChangeLogEntry,
    CoopShareTransaction,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    SubscriptionFactory,
    CoopShareTransactionFactory,
    NOW,
    TODAY,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


@patch.object(PendingChangesDecisionManager, "revoke", autospec=True)
class TestRevokeMemberChangesApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self.now = mock_timezone(self, NOW)

    def test_post_loggedInAsNormalMember_returns403(self, _: MagicMock):
        self.client.force_login(MemberFactory.create())

        response = self._post(members=[], put_on_waiting_list=False)

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_post_fingerprintMismatch_returns409(self, mock_revoke: MagicMock):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        member = MemberFactory.create()
        self._create_future_subscription(member=member)

        response = self._post(
            members=[{"member_id": member.id, "fingerprint": "outdated"}],
            put_on_waiting_list=False,
        )

        self.assertStatusCode(response, status.HTTP_409_CONFLICT)
        self.assertEqual(
            f"Die offenen Änderungen folgender Mitglieder haben sich in der Zwischenzeit geändert: "
            f"{self._format_member(member)}. Bitte die Liste neu laden und erneut prüfen.",
            response.json(),
        )
        mock_revoke.assert_not_called()

    def test_post_pendingCancellation_returns400(self, mock_revoke: MagicMock):
        member = MemberFactory.create()
        self._create_pending_cancellation(member=member)

        self._assert_rejected_because_of_cancellations(
            member=member, mock_revoke=mock_revoke
        )

    def test_post_contractChangePair_returns400(self, mock_revoke: MagicMock):
        member = MemberFactory.create()
        self._create_pending_cancellation(member=member)
        self._create_future_subscription(member=member)

        self._assert_rejected_because_of_cancellations(
            member=member, mock_revoke=mock_revoke
        )

    def test_post_deletionLogEntry_returns400(self, mock_revoke: MagicMock):
        member = MemberFactory.create()
        SubscriptionChangeLogEntry.objects.create(
            change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
            subscriptions="test",
            admin_confirmed=None,
            user=member,
        )

        self._assert_rejected_because_of_cancellations(
            member=member, mock_revoke=mock_revoke
        )

    def test_post_startedSubscription_returns400(self, mock_revoke: MagicMock):
        member = MemberFactory.create()
        SubscriptionFactory.create(
            member=member,
            admin_confirmed=None,
            start_date=TODAY,
            end_date=TODAY + datetime.timedelta(days=365),
        )

        self._assert_rejected_because_of_started_items(
            member=member, mock_revoke=mock_revoke
        )

    def test_post_startedSharePurchase_returns400(self, mock_revoke: MagicMock):
        member = MemberFactory.create()
        CoopShareTransactionFactory.create(
            member=member,
            admin_confirmed=None,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            valid_at=TODAY,
        )

        self._assert_rejected_because_of_started_items(
            member=member, mock_revoke=mock_revoke
        )

    def test_post_startedContribution_returns400(self, mock_revoke: MagicMock):
        member = MemberFactory.create()
        SolidarityContributionFactory.create(
            member=member,
            admin_confirmed=None,
            start_date=TODAY,
            end_date=TODAY + datetime.timedelta(days=365),
        )

        self._assert_rejected_because_of_started_items(
            member=member, mock_revoke=mock_revoke
        )

    def test_post_default_revokesPendingChangesOfSelectedMembers(
        self, mock_revoke: MagicMock
    ):
        actor = MemberFactory.create(is_superuser=True)
        self.client.force_login(actor)
        member = MemberFactory.create()
        self._create_future_subscription(member=member)
        self._create_future_subscription(member=MemberFactory.create())

        response = self._post(
            members=[
                {"member_id": member.id, "fingerprint": self._get_fingerprint(member)}
            ],
            put_on_waiting_list=True,
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        mock_revoke.assert_called_once_with(
            pending_changes=[
                UnconfirmedChangesProvider.get_pending_changes_by_member(
                    member_ids={member.id}
                )[member.id]
            ],
            put_on_waiting_list=True,
            actor=TapirUser.objects.get(id=actor.id),
            cache={},
        )

    def _assert_rejected_because_of_cancellations(
        self, member: Member, mock_revoke: MagicMock
    ):
        self._assert_rejected(
            member=member,
            expected_message="Kündigungen und Vertragsänderungen können nicht widerrufen werden. "
            f"Betroffene Mitglieder: {self._format_member(member)}",
            mock_revoke=mock_revoke,
        )

    def _assert_rejected_because_of_started_items(
        self, member: Member, mock_revoke: MagicMock
    ):
        self._assert_rejected(
            member=member,
            expected_message="Nur zukünftige Zeichnungen können widerrufen werden. "
            f"Betroffene Mitglieder: {self._format_member(member)}",
            mock_revoke=mock_revoke,
        )

    def _assert_rejected(
        self, member: Member, expected_message: str, mock_revoke: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._post(
            members=[
                {"member_id": member.id, "fingerprint": self._get_fingerprint(member)}
            ],
            put_on_waiting_list=False,
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(expected_message, response.json())
        mock_revoke.assert_not_called()

    def _post(self, members: list[dict], put_on_waiting_list: bool):
        return self.client.post(
            reverse("subscriptions:revoke_member_changes"),
            data={"members": members, "put_on_waiting_list": put_on_waiting_list},
            content_type="application/json",
        )

    def _create_pending_cancellation(self, member: Member) -> Subscription:
        return SubscriptionFactory.create(
            member=member,
            admin_confirmed=self.now,
            cancellation_ts=self.now,
            cancellation_admin_confirmed=None,
        )

    @staticmethod
    def _create_future_subscription(member: Member) -> Subscription:
        return SubscriptionFactory.create(
            member=member,
            admin_confirmed=None,
            start_date=TODAY + datetime.timedelta(days=30),
            end_date=TODAY + datetime.timedelta(days=395),
        )

    @staticmethod
    def _get_fingerprint(member: Member) -> str:
        pending_changes = UnconfirmedChangesProvider.get_pending_changes_by_member(
            member_ids={member.id}
        )[member.id]
        return UnconfirmedChangesProvider.build_fingerprint(pending_changes)

    @staticmethod
    def _format_member(member: Member) -> str:
        return f"{member.first_name} {member.last_name} #{member.member_no}"
