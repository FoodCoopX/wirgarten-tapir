from decimal import Decimal

from django.urls import reverse
from rest_framework import status

from tapir.bidding_round.config import BIDDING_ROUND_STATUS_CLOSED
from tapir.bidding_round.tests.helpers import bid_payload, create_open_round
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    ProductCapacityFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestPublicResultsView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)

    def test_get_inactiveRound_returns404(self):
        bidding_round = create_open_round()
        bidding_round.status = BIDDING_ROUND_STATUS_CLOSED
        bidding_round.save()

        response = self.client.get(
            reverse("bidding_rounds:public_results", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_get_activeRound_returnsAggregates(self):
        bidding_round = create_open_round()
        ProductCapacityFactory.create(
            period=bidding_round.growing_period,
            product_type=bidding_round.product_type,
            capacity=100,
        )
        member = MemberFactory.create()
        self.client.force_login(member)
        self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=bid_payload(bidding_round, amount="80.00"),
            content_type="application/json",
        )

        response = self.client.get(
            reverse("bidding_rounds:public_results", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual("1000.00", response.data["target_per_year"])
        self.assertEqual(96.0, response.data["coverage_percent"])
        self.assertEqual("yellow", response.data["coverage_status"])
        self.assertEqual("100.00", response.data["capacity_shares"])
        self.assertEqual(Decimal("1"), Decimal(response.data["current_shares"]))
        self.assertEqual(1.0, response.data["utilization_percent"])
        self.assertEqual("80.00", response.data["bidder_average_per_share_per_month"])
        self.assertEqual(96.0, response.data["levels"]["yellow"]["coverage_percent"])
