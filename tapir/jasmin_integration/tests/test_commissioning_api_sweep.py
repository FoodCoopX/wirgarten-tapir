from unittest.mock import patch, Mock

import apps.commissioning.urls
from django.urls import URLPattern, URLResolver

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestCommissioningApiSweep(TapirIntegrationTest):
    """Catches Jasmin endpoints that crash inside Tapir, for example because of a
    setting Jasmin reads that Tapir doesn't define."""

    URL_PREFIX = "/api/commissioning/"

    def test_get_everyEndpointWithoutParameters_noServerError(self, _: Mock):
        # Like Jasmin's frontend inside Tapir: authenticated by the Tapir session.
        self.client.force_login(MemberFactory.create(is_superuser=True))
        self.client.raise_request_exception = False

        for path in self._get_paths_without_parameters(
            patterns=apps.commissioning.urls.urlpatterns, prefix=self.URL_PREFIX
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertLess(response.status_code, 500)

    @classmethod
    def _get_paths_without_parameters(
        cls, patterns: list[URLPattern | URLResolver], prefix: str
    ) -> list[str]:
        paths = set()
        for pattern in patterns:
            route = str(pattern.pattern).removeprefix("^").removesuffix("$")
            if "<" in route or "(?P" in route:
                continue
            if isinstance(pattern, URLResolver):
                paths.update(
                    cls._get_paths_without_parameters(
                        patterns=pattern.url_patterns, prefix=prefix + route
                    )
                )
            else:
                paths.add((prefix + route).replace("\\", ""))
        return sorted(paths)
