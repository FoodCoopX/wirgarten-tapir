import datetime

from django.db.models import Model
from django.urls import reverse
from rest_framework import status

from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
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


class TestRevokeMemberChangesApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self.now = mock_timezone(self, NOW)

    def test_post_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self._post(members=[])

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_post_fingerprintMismatch_returns409(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        member = MemberFactory.create()
        creation = self._create_future_subscription(member=member)

        response = self._post(
            members=[{"member_id": member.id, "fingerprint": "outdated"}]
        )

        self.assertStatusCode(response, status.HTTP_409_CONFLICT)
        self.assertEqual(
            f"Die offenen Änderungen folgender Mitglieder haben sich in der Zwischenzeit geändert: "
            f"{self._format_member(member)}. Bitte die Liste neu laden und erneut prüfen.",
            response.json(),
        )
        self.assertTrue(Subscription.objects.filter(id=creation.id).exists())

    def test_post_pendingCancellation_returns400(self):
        member = MemberFactory.create()
        cancellation = SubscriptionFactory.create(
            member=member,
            admin_confirmed=self.now,
            cancellation_ts=self.now,
            cancellation_admin_confirmed=None,
        )

        self._assert_rejected_because_of_cancellations(
            member=member, objects_to_keep=[cancellation]
        )

    def test_post_contractChangePair_returns400(self):
        member = MemberFactory.create()
        old_subscription = SubscriptionFactory.create(
            member=member,
            admin_confirmed=self.now,
            cancellation_ts=self.now,
            cancellation_admin_confirmed=None,
        )
        new_subscription = self._create_future_subscription(member=member)

        self._assert_rejected_because_of_cancellations(
            member=member, objects_to_keep=[old_subscription, new_subscription]
        )

    def test_post_deletionLogEntry_returns400(self):
        member = MemberFactory.create()
        deletion = SubscriptionChangeLogEntry.objects.create(
            change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
            subscriptions="test",
            admin_confirmed=None,
            user=member,
        )

        self._assert_rejected_because_of_cancellations(
            member=member, objects_to_keep=[deletion]
        )

    def test_post_startedSubscription_returns400(self):
        member = MemberFactory.create()
        subscription = SubscriptionFactory.create(
            member=member,
            admin_confirmed=None,
            start_date=TODAY,
            end_date=TODAY + datetime.timedelta(days=365),
        )

        self._assert_rejected_because_of_started_items(
            member=member, objects_to_keep=[subscription]
        )

    def test_post_startedSharePurchase_returns400(self):
        member = MemberFactory.create()
        share_purchase = CoopShareTransactionFactory.create(
            member=member,
            admin_confirmed=None,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            valid_at=TODAY,
        )

        self._assert_rejected_because_of_started_items(
            member=member, objects_to_keep=[share_purchase]
        )

    def test_post_startedContribution_returns400(self):
        member = MemberFactory.create()
        contribution = SolidarityContributionFactory.create(
            member=member,
            admin_confirmed=None,
            start_date=TODAY,
            end_date=TODAY + datetime.timedelta(days=365),
        )

        self._assert_rejected_because_of_started_items(
            member=member, objects_to_keep=[contribution]
        )

    def test_post_onlyFutureItems_returns200(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        member = MemberFactory.create()
        self._create_future_subscription(member=member)
        CoopShareTransactionFactory.create(
            member=member,
            admin_confirmed=None,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            valid_at=TODAY + datetime.timedelta(days=30),
        )
        SolidarityContributionFactory.create(
            member=member,
            admin_confirmed=None,
            start_date=TODAY + datetime.timedelta(days=30),
            end_date=TODAY + datetime.timedelta(days=395),
        )

        response = self._post(
            members=[
                {"member_id": member.id, "fingerprint": self._get_fingerprint(member)}
            ]
        )

        self.assertStatusCode(response, status.HTTP_200_OK)

    def _assert_rejected_because_of_cancellations(
        self, member: Member, objects_to_keep: list[Model]
    ):
        self._assert_rejected(
            member=member,
            expected_message="Kündigungen und Vertragsänderungen können nicht widerrufen werden. "
            f"Betroffene Mitglieder: {self._format_member(member)}",
            objects_to_keep=objects_to_keep,
        )

    def _assert_rejected_because_of_started_items(
        self, member: Member, objects_to_keep: list[Model]
    ):
        self._assert_rejected(
            member=member,
            expected_message="Nur zukünftige Zeichnungen können widerrufen werden. "
            f"Betroffene Mitglieder: {self._format_member(member)}",
            objects_to_keep=objects_to_keep,
        )

    def _assert_rejected(
        self, member: Member, expected_message: str, objects_to_keep: list[Model]
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._post(
            members=[
                {"member_id": member.id, "fingerprint": self._get_fingerprint(member)}
            ]
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(expected_message, response.json())
        for obj in objects_to_keep:
            self.assertTrue(type(obj).objects.filter(id=obj.id).exists())

    def _post(self, members: list[dict]):
        return self.client.post(
            reverse("subscriptions:revoke_member_changes"),
            data={"members": members, "put_on_waiting_list": False},
            content_type="application/json",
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
