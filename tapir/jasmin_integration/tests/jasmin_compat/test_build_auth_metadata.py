from unittest.mock import patch, Mock

from apps.shared.tenants.models import Tenant
from django.conf import settings

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.jasmin_integration import jasmin_compat
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestBuildAuthMetadata(TapirIntegrationTest):
    def test_buildAuthMetadata_default_returnsTheUserAsJasminsFrontendStoresIt(
        self, _: Mock
    ):
        admin = MemberFactory.create(is_superuser=True)
        tenant = Tenant.objects.get(schema_name=settings.JASMIN_TENANT_SCHEMA_NAME)

        auth_metadata = jasmin_compat.build_auth_metadata(user=admin, tenant=tenant)

        self.assertEqual({"user"}, set(auth_metadata.keys()))
        self.assertEqual(admin.email, auth_metadata["user"]["email"])
        self.assertIn("admin", auth_metadata["user"]["roles"])
        self.assertIsNone(auth_metadata["user"]["member_id"])
