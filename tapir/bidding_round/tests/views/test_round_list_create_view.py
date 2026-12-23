from django.test import override_settings
import datetime

from django.urls import reverse
from rest_framework import status

from tapir.bidding_round.models import BiddingRound
from tapir.bidding_round.tests.factories import BiddingRoundFactory
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


@override_settings(BIDDING_ROUND_FEATURE_ENABLED=True)
class TestRoundListCreateView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)
        self.client.force_login(MemberFactory.create(is_superuser=True, is_staff=True))

    def test_get_default_returnsAllRounds(self):
        BiddingRoundFactory.create_batch(2)

        response = self.client.get(reverse("bidding_rounds:round_list_create"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(2, len(response.data))

    def test_post_default_createsRound(self):
        growing_period = GrowingPeriodFactory.create()
        product_type = ProductTypeFactory.create()

        response = self.client.post(
            reverse("bidding_rounds:round_list_create"),
            data={
                "growing_period_id": growing_period.id,
                "name": "Beitragsrunde Test",
                "end_at": (get_now(cache={}) + datetime.timedelta(days=1)).isoformat(),
                "product_type_id": product_type.id,
                "target_amount_per_year": "1000.00",
                "update_existing_contracts": True,
            },
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_201_CREATED)
        bidding_round = BiddingRound.objects.get()
        self.assertEqual("Beitragsrunde Test", bidding_round.name)
        self.assertEqual(product_type.id, bidding_round.product_type_id)
        self.assertTrue(bidding_round.update_existing_contracts)

    def test_post_withoutUpdateExistingContracts_returns400(self):
        growing_period = GrowingPeriodFactory.create()
        product_type = ProductTypeFactory.create()

        response = self.client.post(
            reverse("bidding_rounds:round_list_create"),
            data={
                "growing_period_id": growing_period.id,
                "name": "Beitragsrunde Test",
                "end_at": (get_now(cache={}) + datetime.timedelta(days=1)).isoformat(),
                "product_type_id": product_type.id,
                "target_amount_per_year": "1000.00",
            },
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(BiddingRound.objects.exists())

    def test_post_withoutProductType_returns400(self):
        growing_period = GrowingPeriodFactory.create()

        response = self.client.post(
            reverse("bidding_rounds:round_list_create"),
            data={
                "growing_period_id": growing_period.id,
                "name": "Beitragsrunde Test",
                "end_at": (get_now(cache={}) + datetime.timedelta(days=1)).isoformat(),
            },
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(BiddingRound.objects.exists())
