from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.bidding_round.tests.helpers import create_open_round
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import ProductFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(BIDDING_ROUND_FEATURE_ENABLED=True)
class TestPublicDataView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)

    def test_get_noActiveRound_reportsEnded(self):
        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual("ended", response.data["round_status"])
        self.assertIsNone(response.data["round"])

    def test_get_productWithoutPrice_hidesTheProduct(self):
        bidding_round = create_open_round()
        ProductFactory.create(type=bidding_round.product_type)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(1, len(response.data["biddable_product"]["products"]))

    def test_get_activeRound_returnsRoundAndProduct(self):
        create_open_round()

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual("active", response.data["round_status"])
        self.assertEqual(1, len(response.data["biddable_product"]["products"]))
        self.assertEqual(
            "90.00", response.data["biddable_product"]["products"][0]["reference_value"]
        )
