from unittest.mock import ANY, MagicMock, patch

from django.urls import reverse
from rest_framework import status

from tapir.accounts.services.email_verification_service import (
    EmailVerificationService,
)
from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(EmailVerificationService, "send_verification_email", autospec=True)
@patch.object(KeycloakUserManager, "create_keycloak_user_if_necessary", autospec=True)
class TestResendVerificationEmailApiViewPost(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def _post(self, member_id: str):
        return self.client.post(
            reverse("accounts:resend_verification_email") + f"?member_id={member_id}"
        )

    def test_post_loggedInAsNormalMember_returns403AndSendsNothing(
        self, mock_create_keycloak_user: MagicMock, mock_send: MagicMock
    ):
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)

        response = self._post(member_id=member.id)

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)
        mock_create_keycloak_user.assert_not_called()
        mock_send.assert_not_called()

    def test_post_unknownMember_returns404(
        self, mock_create_keycloak_user: MagicMock, mock_send: MagicMock
    ):
        self._login_as_admin()

        response = self._post(member_id="unknown")

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)
        mock_send.assert_not_called()

    def test_post_default_createsKeycloakAccountIfNecessaryAndSendsTheEmail(
        self, mock_create_keycloak_user: MagicMock, mock_send: MagicMock
    ):
        admin = self._login_as_admin()
        member = MemberFactory.create()

        response = self._post(member_id=member.id)

        self.assertStatusCode(response, status.HTTP_200_OK)
        mock_create_keycloak_user.assert_called_once_with(
            user=member, initial_password=None
        )
        mock_send.assert_called_once_with(user=member, actor=ANY)
        self.assertEqual(admin.id, mock_send.call_args.kwargs["actor"].id)
