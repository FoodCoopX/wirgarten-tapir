import datetime
from decimal import Decimal
from unittest.mock import patch

from tapir.bidding_round.services.bidding_round_auto_renewed_service import (
    BiddingRoundAutoRenewedService,
)
from tapir.bidding_round.tests.factories import (
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.subscriptions.services.automatic_subscription_renewal_service import (
    AutomaticSubscriptionRenewalService,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    ProductFactory,
    ProductPriceFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestBiddingRoundAutoRenewedService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def _get_auto_renewed_per_year(self, subscription, bidding_round):
        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={subscription},
        ):
            return {
                entry["member_id"]: entry
                for entry in BiddingRoundAutoRenewedService.get_auto_renewed_by_member(
                    bidding_round, cache={}
                ).values()
            }, BiddingRoundAutoRenewedService.get_auto_renewed_per_year(
                bidding_round, cache={}
            )

    def _create_subscription(self, bidding_round, quantity=1, price_override=None):
        product = ProductFactory.create(type=bidding_round.product_type)
        ProductPriceFactory.create(
            product=product,
            price=Decimal("90.00"),
            size=1,
            valid_from=bidding_round.growing_period.start_date
            - datetime.timedelta(days=1),
        )
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("90.00"),
        )
        member = MemberFactory.create()
        subscription = SubscriptionFactory.create(
            member=member,
            product=product,
            period=bidding_round.growing_period,
            quantity=quantity,
            start_date=bidding_round.growing_period.start_date,
            end_date=bidding_round.growing_period.end_date,
        )
        if price_override is not None:
            subscription.price_override = price_override
            subscription.save()
        return subscription

    def test_getAutoRenewedPerYear_customPricedSubscription_usesKeptPrice(self):
        bidding_round = BiddingRoundFactory.create()
        subscription = self._create_subscription(
            bidding_round, quantity=2, price_override=Decimal("25.00")
        )

        entries, per_year = self._get_auto_renewed_per_year(subscription, bidding_round)

        entry = entries[subscription.member_id]
        self.assertEqual(Decimal("25.00"), entry["monthly_reference"])
        self.assertEqual(Decimal("300.00"), entry["yearly_reference"])
        self.assertEqual(Decimal("300.00"), per_year)

    def test_getAutoRenewedPerYear_freeSubscription_countsZero(self):
        bidding_round = BiddingRoundFactory.create()
        subscription = self._create_subscription(
            bidding_round, price_override=Decimal("0")
        )

        entries, per_year = self._get_auto_renewed_per_year(subscription, bidding_round)

        entry = entries[subscription.member_id]
        self.assertEqual(Decimal("0"), entry["monthly_reference"])
        self.assertEqual(Decimal("0"), entry["yearly_reference"])
        self.assertEqual(Decimal("0"), per_year)

    def test_getAutoRenewedPerYear_withoutIndividualPrice_usesReferenceValue(self):
        bidding_round = BiddingRoundFactory.create()
        subscription = self._create_subscription(bidding_round, quantity=2)

        entries, per_year = self._get_auto_renewed_per_year(subscription, bidding_round)

        entry = entries[subscription.member_id]
        self.assertEqual(Decimal("180.00"), entry["monthly_reference"])
        self.assertEqual(Decimal("2160.00"), entry["yearly_reference"])
        self.assertEqual(Decimal("2160.00"), per_year)
