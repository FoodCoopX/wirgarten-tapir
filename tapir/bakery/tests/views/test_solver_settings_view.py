from django.urls import reverse
from rest_framework import status

from tapir.bakery.services.solver_settings_service import (
    PREVIEW_TIME_LIMIT_SECONDS,
    SolverSettingsService,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

SETTINGS = {
    "extrapolate_preferences": True,
    "extrapolation_threshold_percent": 40,
    "even_distribution_weight": 70,
}


class TestSolverSettingsView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.url = reverse("bakery:solver-settings")
        self.client.force_login(MemberFactory.create(is_superuser=True))

    def _put(self, **overrides):
        return self.client.put(
            self.url, {**SETTINGS, **overrides}, content_type="application/json"
        )

    def test_get_default_returnsTheDefaultsAndTheTimeLimit(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data,
            {
                "extrapolate_preferences": False,
                "extrapolation_threshold_percent": 33,
                "even_distribution_weight": 0,
                "time_limit_seconds": PREVIEW_TIME_LIMIT_SECONDS,
            },
        )

    def test_put_default_savesTheSettings(self):
        response = self._put()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        settings = SolverSettingsService.get_settings(cache={})
        self.assertTrue(settings.extrapolate_preferences)
        self.assertEqual(settings.extrapolation_threshold_percent, 40)
        self.assertEqual(settings.even_distribution_weight, 70)

    def test_put_valueOutOfRange_returns400AndSavesNothing(self):
        for field, value in (
            ("extrapolation_threshold_percent", 101),
            ("even_distribution_weight", -1),
        ):
            with self.subTest(field=field):
                response = self._put(**{field: value})

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(
                    SolverSettingsService.get_settings(
                        cache={}
                    ).even_distribution_weight,
                    0,
                )

    def test_get_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_put_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self._put()

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
