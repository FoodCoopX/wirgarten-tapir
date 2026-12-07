from unittest.mock import patch, MagicMock

from django.urls import reverse
from rest_framework import status

from tapir.subscriptions.services.pending_changes_decision_manager import (
    PendingChangesDecisionManager,
)
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    UnconfirmedChangesProvider,
)
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory, SubscriptionFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(PendingChangesDecisionManager, "confirm", autospec=True)
class TestConfirmMemberChangesApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_post_loggedInAsNormalMember_returns403(self, _: MagicMock):
        self.client.force_login(MemberFactory.create())

        response = self._post(members=[])

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_post_fingerprintMismatch_returns409AndConfirmsNothing(
        self, mock_confirm: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        member_1 = MemberFactory.create()
        SubscriptionFactory.create(member=member_1, admin_confirmed=None)
        member_2 = MemberFactory.create()
        SubscriptionFactory.create(member=member_2, admin_confirmed=None)

        response = self._post(
            members=[
                {
                    "member_id": member_1.id,
                    "fingerprint": self._get_fingerprint(member_1),
                },
                {"member_id": member_2.id, "fingerprint": "outdated"},
            ]
        )

        self.assertStatusCode(response, status.HTTP_409_CONFLICT)
        mock_confirm.assert_not_called()

    def test_post_default_confirmsPendingChangesOfSelectedMembers(
        self, mock_confirm: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        member = MemberFactory.create()
        SubscriptionFactory.create(member=member, admin_confirmed=None)
        SubscriptionFactory.create(admin_confirmed=None)

        response = self._post(
            members=[
                {"member_id": member.id, "fingerprint": self._get_fingerprint(member)}
            ]
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        mock_confirm.assert_called_once_with(
            pending_changes=[
                UnconfirmedChangesProvider.get_pending_changes_by_member(
                    member_ids={member.id}
                )[member.id]
            ],
            cache={},
        )

    def _post(self, members: list[dict]):
        return self.client.post(
            reverse("subscriptions:confirm_member_changes"),
            data={"members": members},
            content_type="application/json",
        )

    @staticmethod
    def _get_fingerprint(member: Member) -> str:
        pending_changes = UnconfirmedChangesProvider.get_pending_changes_by_member(
            member_ids={member.id}
        )[member.id]
        return UnconfirmedChangesProvider.build_fingerprint(pending_changes)
