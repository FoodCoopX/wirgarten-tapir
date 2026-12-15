from unittest.mock import patch, Mock, MagicMock

from apps.shared.tenants.models import Tenant
from django.conf import settings

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
)
from tapir.jasmin_integration.jasmin_api_client import JasminApiClient
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestSynchroniseTenant(TapirIntegrationTest):
    def test_synchroniseTenant_default_copiesTheSiteParametersToTheTenant(
        self, _: Mock
    ):
        api = JasminApiClient(user=MemberFactory.create(is_superuser=True))

        JasminSynchronisationService.synchronise_tenant(
            api=api, cache=self._build_cache()
        )

        tenant = Tenant.objects.get(schema_name=settings.JASMIN_TENANT_SCHEMA_NAME)
        self.assertEqual(
            {
                "name": "WirGarten Lüneburg eG",
                "address": "Vögelser Str. 25",
                "zip_code": "21339",
                "city": "Lüneburg",
                "email": "kontakt@example.com",
                "phone_number": "+49 4131 123456",
                "website": "https://lueneburg.example.com",
            },
            {
                field: getattr(tenant, field)
                for field in [
                    "name",
                    "address",
                    "zip_code",
                    "city",
                    "email",
                    "phone_number",
                    "website",
                ]
            },
        )

    @patch.object(JasminApiClient, "update", autospec=True)
    def test_synchroniseTenant_tenantAlreadyUpToDate_sendsNoUpdate(
        self, mock_update: MagicMock, _: Mock
    ):
        Tenant.objects.filter(schema_name=settings.JASMIN_TENANT_SCHEMA_NAME).update(
            name="WirGarten Lüneburg eG",
            address="Vögelser Str. 25",
            zip_code="21339",
            city="Lüneburg",
            email="kontakt@example.com",
            phone_number="+49 4131 123456",
            website="https://lueneburg.example.com",
        )

        JasminSynchronisationService.synchronise_tenant(
            api=JasminApiClient(user=MemberFactory.build()),
            cache=self._build_cache(),
        )

        mock_update.assert_not_called()

    @staticmethod
    def _build_cache() -> dict:
        cache = {}
        for key, value in {
            ParameterKeys.SITE_NAME: "WirGarten Lüneburg eG",
            ParameterKeys.SITE_STREET: "Vögelser Str. 25",
            ParameterKeys.SITE_POSTCODE: "21339",
            ParameterKeys.SITE_CITY: "Lüneburg",
            ParameterKeys.SITE_EMAIL: "kontakt@example.com",
            ParameterKeys.SITE_ADMIN_TELEPHONE: "+49 4131 123456",
            ParameterKeys.SITE_WEBSITE_LINK: "https://lueneburg.example.com",
        }.items():
            mock_parameter_value(cache=cache, key=key, value=value)
        return cache
