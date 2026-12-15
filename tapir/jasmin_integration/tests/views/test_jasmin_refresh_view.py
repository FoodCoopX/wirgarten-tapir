from unittest.mock import patch, Mock

from django.urls import reverse
from rest_framework import status

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestJasminRefreshView(TapirIntegrationTest):
    def test_post_loggedInAsAdmin_returnsNewAccessToken(self, _: Mock):
        admin = MemberFactory.create(is_superuser=True)
        self.client.force_login(admin)

        response = self.client.post(reverse("jasmin_refresh"))

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertNotEqual("", response.json()["access"])
        self.assertEqual(admin.email, response.json()["user"]["email"])

    def test_post_notLoggedIn_returns401(self, _: Mock):
        response = self.client.post(reverse("jasmin_refresh"))

        self.assertEqual(status.HTTP_401_UNAUTHORIZED, response.status_code)
