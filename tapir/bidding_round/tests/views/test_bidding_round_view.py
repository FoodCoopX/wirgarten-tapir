from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(BIDDING_ROUND_FEATURE_ENABLED=True)
class TestBiddingRoundView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_get_featureDisabled_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, False)

        response = self.client.get(reverse("bidding_rounds:bidding_rounds"))

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    @override_settings(BIDDING_ROUND_FEATURE_ENABLED=False)
    def test_get_featureSettingOff_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)

        response = self.client.get(reverse("bidding_rounds:bidding_rounds"))

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_get_urlFlagOff_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, False)

        response = self.client.get(reverse("bidding_rounds:bidding_rounds"))

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_get_featureEnabled_returns200(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)

        response = self.client.get(reverse("bidding_rounds:bidding_rounds"))

        self.assertStatusCode(response, status.HTTP_200_OK)
