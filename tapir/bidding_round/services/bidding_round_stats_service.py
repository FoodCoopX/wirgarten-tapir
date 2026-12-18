from decimal import Decimal

from tapir.bidding_round.models import Bid, BiddingRound
from tapir.bidding_round.serializers import RoundResultsResponseSerializer
from tapir.bidding_round.services.bidding_round_auto_renewed_service import (
    BiddingRoundAutoRenewedService,
)
from tapir.bidding_round.services.bidding_round_bid_amount_service import (
    BiddingRoundBidAmountService,
)
from tapir.bidding_round.services.bidding_round_financing_service import (
    BiddingRoundFinancingService,
)
from tapir.wirgarten.models import Product


class BiddingRoundStatsService:
    """Entry point for the bidding round statistics.

    The amounts, the financing figures and the auto-renewed members live in
    their own services; this class keeps the public API stable for callers.
    """

    @classmethod
    def get_target_per_year(cls, bidding_round: BiddingRound) -> Decimal:
        return BiddingRoundFinancingService.get_target_per_year(bidding_round)

    @classmethod
    def get_level_position(cls, level: int, bidding_round: BiddingRound) -> Decimal:
        return BiddingRoundBidAmountService.get_level_position(level, bidding_round)

    @classmethod
    def clamp_position(cls, position: Decimal) -> Decimal:
        return BiddingRoundBidAmountService.clamp_position(position)

    @classmethod
    def get_default_position(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        return BiddingRoundFinancingService.get_default_position(bidding_round, cache)

    @classmethod
    def get_counting_amount(cls, bid: Bid) -> Decimal:
        return BiddingRoundBidAmountService.get_counting_amount(bid)

    @classmethod
    def get_amount_for_position(cls, bid: Bid, position: Decimal) -> Decimal:
        return BiddingRoundBidAmountService.get_amount_for_position(bid, position)

    @classmethod
    def get_effective_amount(cls, bid: Bid, position: Decimal) -> Decimal:
        return BiddingRoundBidAmountService.get_effective_amount(bid, position)

    @classmethod
    def get_bid_monthly_amount(cls, bid: Bid, position: Decimal) -> Decimal:
        return BiddingRoundBidAmountService.get_bid_monthly_amount(bid, position)

    @classmethod
    def get_product_size(
        cls, product: Product, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        return BiddingRoundBidAmountService.get_product_size(
            product, bidding_round, cache
        )

    @classmethod
    def get_reached_per_year(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None = None,
        *,
        cache: dict,
    ) -> Decimal:
        return BiddingRoundFinancingService.get_reached_per_year(
            bidding_round, position, cache=cache
        )

    @classmethod
    def get_auto_renewed_by_member(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> dict:
        return BiddingRoundAutoRenewedService.get_auto_renewed_by_member(
            bidding_round, cache
        )

    @classmethod
    def get_auto_renewed_per_year(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        return BiddingRoundAutoRenewedService.get_auto_renewed_per_year(
            bidding_round, cache
        )

    @classmethod
    def get_auto_renewed_shares(cls, bidding_round, cache) -> Decimal:
        return BiddingRoundAutoRenewedService.get_auto_renewed_shares(
            bidding_round, cache
        )

    @classmethod
    def build_financing_projection(
        cls, bidding_round, cache, include_auto_renewed=True
    ) -> dict:
        return BiddingRoundFinancingService.build_financing_projection(
            bidding_round, cache, include_auto_renewed
        )

    @classmethod
    def build_locked_average_bid(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None,
        surcharge_percent: Decimal | None,
        surcharge_on_bids: bool,
        surcharge_on_average: bool,
        cache: dict,
    ) -> dict:
        return BiddingRoundFinancingService.build_locked_average_bid(
            bidding_round,
            position,
            surcharge_percent,
            surcharge_on_bids,
            surcharge_on_average,
            cache,
        )

    @classmethod
    def build_non_bidder_rate_per_share(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        return BiddingRoundFinancingService.build_non_bidder_rate_per_share(
            bidding_round, cache
        )

    @classmethod
    def build_extra_positions(cls, bidding_round: BiddingRound, cache: dict) -> dict:
        return BiddingRoundFinancingService.build_extra_positions(bidding_round, cache)

    @classmethod
    def get_coverage_percent(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None = None,
        *,
        cache: dict,
    ) -> float:
        return BiddingRoundFinancingService.get_coverage_percent(
            bidding_round, position, cache=cache
        )

    @classmethod
    def get_bidder_average_per_share_per_month(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None = None,
        *,
        cache: dict,
    ) -> Decimal:
        return BiddingRoundFinancingService.get_bidder_average_per_share_per_month(
            bidding_round, position, cache=cache
        )

    @classmethod
    def get_bidder_average_per_month(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None = None,
        *,
        cache: dict,
    ) -> Decimal:
        return BiddingRoundFinancingService.get_bidder_average_per_month(
            bidding_round, position, cache=cache
        )

    @classmethod
    def get_recommended_level(cls, bidding_round: BiddingRound, cache: dict) -> int:
        return BiddingRoundFinancingService.get_recommended_level(bidding_round, cache)

    @classmethod
    def get_coverage_status(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None = None,
        *,
        cache: dict,
    ) -> str:
        return BiddingRoundFinancingService.get_coverage_status(
            bidding_round, position, cache=cache
        )

    @classmethod
    def build_levels_evaluation(cls, bidding_round: BiddingRound, cache: dict) -> dict:
        return BiddingRoundFinancingService.build_levels_evaluation(
            bidding_round, cache
        )

    @classmethod
    def get_capacity_shares(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        return BiddingRoundFinancingService.get_capacity_shares(bidding_round, cache)

    @classmethod
    def get_current_shares(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        return BiddingRoundFinancingService.get_current_shares(bidding_round, cache)

    @classmethod
    def get_utilization_percent(cls, capacity: Decimal, current: Decimal) -> float:
        return BiddingRoundFinancingService.get_utilization_percent(capacity, current)

    @classmethod
    def build_public_evaluation(cls, bidding_round: BiddingRound, cache: dict) -> dict:
        return BiddingRoundFinancingService.build_public_evaluation(
            bidding_round, cache
        )

    @classmethod
    def build_admin_evaluation(
        cls,
        bidding_round: BiddingRound,
        cache: dict,
        position: Decimal | None = None,
    ) -> dict:
        if position is None:
            position = BiddingRoundFinancingService.get_default_position(
                bidding_round, cache
            )
        position = BiddingRoundBidAmountService.clamp_position(position)
        bids = bidding_round.bids.select_related("member", "product", "round")
        auto_renewed = (
            BiddingRoundAutoRenewedService.get_auto_renewed_by_member(
                bidding_round, cache
            )
            if bidding_round.include_auto_renewed
            else {}
        )
        data = {
            "bidding_procedure": bidding_round.bidding_procedure,
            "bid_levels": bidding_round.bid_levels,
            "round_product_type_id": bidding_round.product_type_id,
            "include_auto_renewed": bidding_round.include_auto_renewed,
            "auto_renewed_per_year": str(
                sum(
                    (entry["yearly_reference"] for entry in auto_renewed.values()),
                    Decimal("0"),
                )
            ),
            "auto_renewed": list(auto_renewed.values()),
            "extra_positions": BiddingRoundFinancingService.build_extra_positions(
                bidding_round, cache
            ),
            "non_bidder_rate_per_share": str(
                BiddingRoundFinancingService.build_non_bidder_rate_per_share(
                    bidding_round, cache
                )
            ),
            "bid_range_position": float(position),
            "recommended_level": BiddingRoundFinancingService.get_recommended_level(
                bidding_round, cache
            ),
            "coverage_status": BiddingRoundFinancingService.get_coverage_status(
                bidding_round, position, cache=cache
            ),
            "levels": BiddingRoundFinancingService.build_levels_evaluation(
                bidding_round, cache
            ),
            "target_per_year": str(
                BiddingRoundFinancingService.get_target_per_year(bidding_round)
            ),
            "reached_per_year": str(
                BiddingRoundFinancingService.get_reached_per_year(
                    bidding_round, position, cache=cache
                )
            ),
            "coverage_percent": BiddingRoundFinancingService.get_coverage_percent(
                bidding_round, position, cache=cache
            ),
            "average_bid_locked_at": (
                bidding_round.average_bid_locked_at.isoformat()
                if bidding_round.average_bid_locked_at
                else None
            ),
            "locked_bid_range_position": (
                str(bidding_round.locked_bid_range_position)
                if bidding_round.locked_bid_range_position is not None
                else None
            ),
            "locked_surcharge_percent": str(bidding_round.locked_surcharge_percent),
            "locked_surcharge_on_bids": bidding_round.locked_surcharge_on_bids,
            "locked_surcharge_on_average": bidding_round.locked_surcharge_on_average,
            "bidder_count": bids.count(),
            "unconfirmed_bid_count": bids.filter(admin_confirmed__isnull=True).count(),
            "bidder_average_per_month": str(
                BiddingRoundFinancingService.get_bidder_average_per_month(
                    bidding_round, position, cache=cache
                )
            ),
            "bids": bids,
        }
        serialized = RoundResultsResponseSerializer(
            data, context={"position": position}
        ).data
        serialized["bids"] = sorted(
            serialized["bids"], key=lambda row: row["member_name"].lower()
        )
        return serialized
