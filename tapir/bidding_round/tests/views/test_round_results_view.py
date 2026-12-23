from django.test import override_settings
from decimal import Decimal

from django.urls import reverse
from rest_framework import status

from tapir.bidding_round.tests.helpers import create_open_round
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(BIDDING_ROUND_FEATURE_ENABLED=True)
class TestRoundResultsView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)
        self.client.force_login(MemberFactory.create(is_superuser=True, is_staff=True))

    def test_get_noBids_returnsTargetAndZeroBidders(self):
        bidding_round = create_open_round(target_amount_per_year=Decimal("1000.00"))

        response = self.client.get(
            reverse("bidding_rounds:round_results", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual("1000.00", response.data["target_per_year"])
        self.assertEqual(0, response.data["bidder_count"])

    def test_get_positionNotANumber_returns400(self):
        bidding_round = create_open_round(target_amount_per_year=Decimal("1000.00"))

        response = self.client.get(
            reverse("bidding_rounds:round_results", args=[bidding_round.id]),
            {"position": "not-a-number"},
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)

    def test_get_positionAboveMaximum_returnsTheClampedPosition(self):
        bidding_round = create_open_round(target_amount_per_year=Decimal("1000.00"))

        response = self.client.get(
            reverse("bidding_rounds:round_results", args=[bidding_round.id]),
            {"position": "150"},
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(100.0, response.data["bid_range_position"])
