from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.bidding_round.config import BIDDING_ROUND_STATUS_CLOSED
from tapir.bidding_round.tests.helpers import create_open_round
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(BIDDING_ROUND_FEATURE_ENABLED=True)
class TestRoundCloseView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)
        self.client.force_login(MemberFactory.create(is_superuser=True, is_staff=True))

    def test_post_activeRound_closesRound(self):
        bidding_round = create_open_round()

        response = self.client.post(
            reverse("bidding_rounds:round_close", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(BIDDING_ROUND_STATUS_CLOSED, response.data["status"])
        bidding_round.refresh_from_db()
        self.assertEqual(BIDDING_ROUND_STATUS_CLOSED, bidding_round.status)
