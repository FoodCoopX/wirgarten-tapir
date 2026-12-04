from unittest.mock import patch, Mock

from apps.shared.tenants.models import Tenant
from django.conf import settings

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.jasmin_integration import jasmin_compat
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestIssueLoginPayload(TapirIntegrationTest):
    def test_issueLoginPayload_default_returnsWhatJasminsFrontendReads(self, _: Mock):
        admin = MemberFactory.create(is_superuser=True)
        tenant = Tenant.objects.get(schema_name=settings.JASMIN_TENANT_SCHEMA_NAME)

        payload, refresh_token = jasmin_compat.issue_login_payload(
            user=admin, tenant=tenant
        )

        self.assertEqual({"access", "tenant", "user"}, set(payload.keys()))
        self.assertNotEqual("", payload["access"])
        self.assertNotEqual("", refresh_token)
        self.assertEqual(admin.email, payload["user"]["email"])
        self.assertIn("admin", payload["user"]["roles"])
