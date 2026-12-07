from unittest.mock import patch, Mock

from django.urls import reverse
from rest_framework import status

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
    JasminSynchronisationException,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
@patch.object(
    JasminSynchronisationService,
    "synchronise_everything",
    autospec=True,
    return_value=[],
)
class TestJasminTemplateView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_get_loggedInAsAdmin_synchronisesAndPassesAuthMetadata(
        self, mock_synchronise_everything: Mock, _: Mock
    ):
        admin = MemberFactory.create(is_superuser=True)
        self.client.force_login(admin)

        response = self.client.get(reverse("jasmin"))

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        mock_synchronise_everything.assert_called_once()
        self.assertEqual(
            admin.id, mock_synchronise_everything.call_args.kwargs["user"].id
        )
        self.assertEqual(
            admin.email, response.context["jasmin_auth_metadata"]["user"]["email"]
        )

    def test_get_synchronisationFails_showsTheError(
        self, mock_synchronise_everything: Mock, _: Mock
    ):
        mock_synchronise_everything.side_effect = JasminSynchronisationException(
            "Test error"
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("jasmin"))

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual("Test error", response.context["synchronisation_error"])

    def test_get_loggedInAsNormalMember_returns403(
        self, mock_synchronise_everything: Mock, _: Mock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("jasmin"))

        self.assertEqual(status.HTTP_403_FORBIDDEN, response.status_code)
        mock_synchronise_everything.assert_not_called()
