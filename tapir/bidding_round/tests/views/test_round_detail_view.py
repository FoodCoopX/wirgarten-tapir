from django.test import override_settings
from decimal import Decimal

from django.urls import reverse
from rest_framework import status

from tapir.bidding_round.tests.factories import (
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory, ProductFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(BIDDING_ROUND_FEATURE_ENABLED=True)
class TestRoundDetailView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)
        self.client.force_login(MemberFactory.create(is_superuser=True, is_staff=True))

    def test_patch_default_updatesTheFullConfig(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=Decimal("1.0000")
        )

        response = self.client.patch(
            reverse("bidding_rounds:round_detail", args=[bidding_round.id]),
            data={
                "name": "Neuer Name",
                "comment": "",
                "start_at": bidding_round.start_at.isoformat(),
                "end_at": bidding_round.end_at.isoformat(),
                "product_type_id": bidding_round.product_type_id,
                "bidding_procedure": "simple",
                "bid_levels": 1,
                "include_auto_renewed": True,
                "target_amount_per_year": "1200.00",
                "prices": [
                    {
                        "product_id": product.id,
                        "reference_value": "90.00",
                        "min_amount": "70.00",
                        "size": "1.0000",
                    }
                ],
            },
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual("Neuer Name", response.data["name"])
        self.assertEqual("1200.00", response.data["product"]["target_amount_per_year"])
