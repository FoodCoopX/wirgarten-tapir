from decimal import Decimal

from tapir.bidding_round.config import BIDDING_ROUND_PROCEDURE_BID_RANGE
from tapir.bidding_round.models import Bid, BiddingRound, BiddingRoundProductPrice
from tapir.bidding_round.services.product_size_service import ProductSizeService
from tapir.wirgarten.models import Product

BID_RANGE_POSITION_MIN = Decimal("0")
BID_RANGE_POSITION_MAX = Decimal("100")


class BiddingRoundBidAmountService:
    @classmethod
    def get_level_position(cls, level: int, bidding_round: BiddingRound) -> Decimal:
        """Position of a bid level on the 0/100 axis.

        The bid range has two levels (green at 0, red at 100); the simple
        procedure keeps the 0/50/100 axis for one to three levels.
        """
        if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            return Decimal("0") if level == 1 else Decimal("100")
        return Decimal(str((level - 1) * 50))

    @classmethod
    def clamp_position(cls, position: Decimal) -> Decimal:
        return min(max(position, BID_RANGE_POSITION_MIN), BID_RANGE_POSITION_MAX)

    @staticmethod
    def get_counting_amount(bid: Bid) -> Decimal:
        """The amount that counts for totals: the mid position of the range."""
        if bid.round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            return (bid.amount_1 + bid.amount_2) / Decimal("2")
        return bid.amount_2 if bid.amount_2 is not None else bid.amount_1

    @classmethod
    def get_amount_for_position(cls, bid: Bid, position: Decimal) -> Decimal:
        """Amount per share at a position on the 0/100 axis.

        The bid range interpolates linearly between green (0) and red (100).
        A simple round has one amount per level, so the position snaps to the
        nearest level instead of interpolating.
        """
        position = cls.clamp_position(position)
        if bid.round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            return bid.amount_1 + (bid.amount_2 - bid.amount_1) * position / Decimal(
                "100"
            )
        level = round(position / Decimal("50")) + 1
        level = min(max(level, 1), bid.round.bid_levels or 1)
        return getattr(bid, f"amount_{level}")

    @classmethod
    def get_surcharge_factor(cls, bidding_round: BiddingRound) -> Decimal:
        if bidding_round.average_bid_locked_at is None:
            return Decimal("1")
        return Decimal("1") + Decimal(bidding_round.locked_surcharge_percent) / 100

    @classmethod
    def _apply_surcharge_and_cap(
        cls,
        amount: Decimal,
        bid: Bid,
        bidding_round: BiddingRound,
        factor: Decimal,
        surcharge_on_bids: bool,
    ) -> Decimal:
        if not surcharge_on_bids:
            return amount
        amount = amount * factor
        if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            red = bid.amount_2 or bid.amount_1 or Decimal("0")
            amount = min(amount, red)
        return amount

    @classmethod
    def get_effective_amount(cls, bid: Bid, position: Decimal) -> Decimal:
        amount = cls.get_amount_for_position(bid, position)
        bidding_round = bid.round
        return cls._apply_surcharge_and_cap(
            amount,
            bid,
            bidding_round,
            cls.get_surcharge_factor(bidding_round),
            bool(
                bidding_round.average_bid_locked_at is not None
                and bidding_round.locked_surcharge_on_bids
            ),
        )

    @classmethod
    def get_bid_monthly_amount(cls, bid: Bid, position: Decimal) -> Decimal:
        return cls.get_effective_amount(bid, position) * bid.quantity

    @classmethod
    def get_product_size(
        cls, product: Product, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        price = BiddingRoundProductPrice.objects.filter(
            round=bidding_round,
            product=product,
        ).first()
        if price is not None and price.size is not None:
            return Decimal(price.size)
        return ProductSizeService.get_size(
            product, bidding_round.growing_period, cache=cache
        )
