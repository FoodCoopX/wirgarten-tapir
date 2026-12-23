import datetime
from decimal import Decimal

from tapir.bidding_round.config import BIDDING_ROUND_STATUS_ACTIVE
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.tests.factories import (
    BidFactory,
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    ProductFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestConfirmBids(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def _create_active_round(self):
        bidding_round = BiddingRoundFactory.create(
            status=BIDDING_ROUND_STATUS_ACTIVE,
            start_at=get_now(cache={}) - datetime.timedelta(hours=1),
            end_at=get_now(cache={}) + datetime.timedelta(days=1),
            growing_period=GrowingPeriodFactory.create(),
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("90.00"),
            min_amount=Decimal("70.00"),
        )
        return bidding_round, product

    def test_confirmBids_default_setsConfirmationForSelectedBids(self):
        bidding_round, _product = self._create_active_round()
        bid_one = BidFactory.create(round=bidding_round)
        bid_two = BidFactory.create(round=bidding_round)

        updated = BiddingRoundService.confirm_bids(
            bidding_round, bid_ids=[bid_one.id], cache={}
        )

        self.assertEqual(1, updated)
        bid_one.refresh_from_db()
        bid_two.refresh_from_db()
        self.assertIsNotNone(bid_one.admin_confirmed)
        self.assertIsNone(bid_two.admin_confirmed)
