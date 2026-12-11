from unittest.mock import MagicMock, patch

from tapir.accounts.services.email_verification_service import EmailVerificationService
from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestGetVerifiedKeycloakIds(TapirUnitTest):
    @patch.object(KeycloakUserManager, "get_keycloak_client", autospec=True)
    def test_getVerifiedKeycloakIds_default_returnsIdsOfUsersWithVerifiedEmail(
        self, mock_get_keycloak_client: MagicMock
    ):
        mock_client = MagicMock()
        mock_get_keycloak_client.return_value = mock_client
        mock_client.get_users.return_value = [
            {"id": "verified", "emailVerified": True},
            {"id": "unverified", "emailVerified": False},
            {"id": "unknown"},
        ]

        result = EmailVerificationService.get_verified_keycloak_ids()

        self.assertEqual({"verified"}, result)
        mock_client.get_users.assert_called_once_with(
            query={"briefRepresentation": True}
        )
