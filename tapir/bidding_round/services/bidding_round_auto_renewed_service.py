from decimal import Decimal

from tapir.bidding_round.models import BiddingRound
from tapir.bidding_round.services.bidding_round_bid_amount_service import (
    BiddingRoundBidAmountService,
)
from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.bidding_round.services.bidding_round_subscription_price_service import (
    BiddingRoundSubscriptionPriceService,
)
from tapir.subscriptions.services.automatic_subscription_renewal_service import (
    AutomaticSubscriptionRenewalService,
)
from tapir.utils.shortcuts import get_from_cache_or_compute


class BiddingRoundAutoRenewedService:
    @classmethod
    def get_auto_renewed_by_member(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> dict:
        return get_from_cache_or_compute(
            cache,
            ("bidding_round_auto_renewed", bidding_round.id),
            lambda: cls._compute_auto_renewed_by_member(bidding_round, cache),
        )

    @classmethod
    def _compute_auto_renewed_by_member(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> dict:
        bid_member_ids = set(bidding_round.bids.values_list("member_id", flat=True))
        product_type_id = bidding_round.product_type_id
        renewing_subscriptions = (
            AutomaticSubscriptionRenewalService.get_subscriptions_that_will_be_renewed(
                reference_date=bidding_round.growing_period.start_date,
                cache=cache,
            )
        )

        result = {}
        for subscription in renewing_subscriptions:
            if subscription.member_id in bid_member_ids:
                continue
            if subscription.product.type_id != product_type_id:
                continue
            reference_value = BiddingRoundReferenceValueService.get_reference_value(
                bidding_round, subscription.product, cache
            ) or Decimal("0")
            size = BiddingRoundBidAmountService.get_product_size(
                subscription.product, bidding_round, cache
            )
            if BiddingRoundSubscriptionPriceService.has_individual_price(subscription):
                monthly = subscription.price_override
            else:
                monthly = reference_value * size * subscription.quantity
            entry = result.setdefault(
                subscription.member_id,
                {
                    "member_id": subscription.member_id,
                    "member_name": str(subscription.member),
                    "monthly_reference": Decimal("0"),
                    "yearly_reference": Decimal("0"),
                },
            )
            entry["monthly_reference"] += monthly
            entry["yearly_reference"] += monthly * 12

        for entry in result.values():
            entry["monthly_reference"] = entry["monthly_reference"].quantize(
                Decimal("0.01")
            )
            entry["yearly_reference"] = entry["yearly_reference"].quantize(
                Decimal("0.01")
            )

        return result

    @classmethod
    def get_auto_renewed_per_year(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        return sum(
            (
                entry["yearly_reference"]
                for entry in cls.get_auto_renewed_by_member(
                    bidding_round, cache
                ).values()
            ),
            Decimal("0"),
        )

    @classmethod
    def _get_auto_renewed_shares(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        product_type_id = bidding_round.product_type_id
        bid_member_ids = set(bidding_round.bids.values_list("member_id", flat=True))
        subscriptions = (
            AutomaticSubscriptionRenewalService.get_subscriptions_that_will_be_renewed(
                reference_date=bidding_round.growing_period.start_date,
                cache=cache,
            )
        )
        total = Decimal("0")
        for subscription in subscriptions:
            if subscription.member_id in bid_member_ids:
                continue
            if subscription.product.type_id != product_type_id:
                continue
            total += (
                BiddingRoundBidAmountService.get_product_size(
                    subscription.product, bidding_round, cache
                )
                * subscription.quantity
            )
        return total

    @classmethod
    def get_auto_renewed_shares(cls, bidding_round, cache) -> Decimal:
        if not bidding_round.include_auto_renewed:
            return Decimal("0")
        return cls._get_auto_renewed_shares(bidding_round, cache)
