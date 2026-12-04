from unittest.mock import patch, Mock

from apps.shared.auth_cookies import TENANT_REFRESH_COOKIE
from django.urls import reverse
from rest_framework import status

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestJasminLoginView(TapirIntegrationTest):
    LOGIN_DATA = {"email": "admin@example.com", "password": "unused"}

    def test_post_loggedInAsAdmin_returnsTokensAndSetsRefreshCookie(self, _: Mock):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(reverse("jasmin_login"), data=self.LOGIN_DATA)

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertNotEqual("", response.json()["access"])
        self.assertIn(TENANT_REFRESH_COOKIE, response.cookies)

    def test_post_loggedInAsNormalMember_returnsJasminsInvalidCredentialsError(
        self, _: Mock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.post(reverse("jasmin_login"), data=self.LOGIN_DATA)

        self.assertEqual(status.HTTP_400_BAD_REQUEST, response.status_code)
        self.assertEqual("auth.invalid_credentials", response.json()["code"])
