import datetime
from decimal import Decimal

from tapir.bidding_round.config import BIDDING_ROUND_STATUS_CLOSED
from tapir.bidding_round.models import BiddingRoundCreatedSubscription
from tapir.bidding_round.services.bidding_round_contract_row_service import (
    BiddingRoundContractRowService,
)
from tapir.bidding_round.tests.factories import (
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.wirgarten.models import Subscription
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductFactory,
    ProductPriceFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestBiddingRoundContractRowService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def _create_auto_renewed_contract(self, price_override=None, quantity=1):
        period = GrowingPeriodFactory.create(
            start_date=get_now(cache={}).date() + datetime.timedelta(days=30)
        )
        bidding_round = BiddingRoundFactory.create(
            growing_period=period, status=BIDDING_ROUND_STATUS_CLOSED
        )
        bidding_round.average_bid_locked_at = get_now(cache={})
        bidding_round.locked_bidder_average_per_share_per_month = Decimal("80.00")
        bidding_round.save()
        product = ProductFactory.create(type=bidding_round.product_type)
        ProductPriceFactory.create(
            product=product,
            price=Decimal("50.00"),
            size=1,
            valid_from=period.start_date - datetime.timedelta(days=1),
        )
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, reference_value=Decimal("80.00")
        )
        member = MemberFactory.create()
        subscription = SubscriptionFactory.create(
            member=member,
            product=product,
            period=period,
            quantity=quantity,
            start_date=period.start_date,
            end_date=period.end_date,
        )
        subscription.price_mode = Subscription.PriceMode.BIDDING_ROUND_AUTO_RENEWED
        if price_override is not None:
            subscription.price_override = price_override
        subscription.save()
        BiddingRoundCreatedSubscription.objects.create(
            round=bidding_round,
            subscription=subscription,
            is_bidder_contract=False,
        )
        return bidding_round, subscription

    def test_serializeContracts_customPricedAutoRenewedSubscription_showsNoFloor(
        self,
    ):
        bidding_round, _subscription = self._create_auto_renewed_contract(
            price_override=Decimal("25.00")
        )

        rows = BiddingRoundContractRowService.serialize_contracts(
            bidding_round, cache={}
        )

        self.assertEqual(1, len(rows))
        row = rows[0]
        self.assertIsNone(row["non_bidder_floor_per_month"])
        self.assertEqual(Decimal("25.00"), row["amount_per_month"])

    def test_serializeContracts_standardAutoRenewedSubscription_showsFloor(self):
        bidding_round, _subscription = self._create_auto_renewed_contract()

        rows = BiddingRoundContractRowService.serialize_contracts(
            bidding_round, cache={}
        )

        self.assertEqual(1, len(rows))
        row = rows[0]
        self.assertEqual(Decimal("80.00"), row["non_bidder_floor_per_month"])
        self.assertEqual(Decimal("80.00"), row["amount_per_month"])
