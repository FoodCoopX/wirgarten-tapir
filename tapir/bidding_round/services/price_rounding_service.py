from decimal import Decimal, ROUND_CEILING

from tapir.bidding_round.models import BiddingRound


class PriceRoundingService:
    CENT = Decimal("0.01")

    @classmethod
    def round_up(cls, value: Decimal | None, step: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        if step is None or step <= 0 or value <= 0:
            return value.quantize(cls.CENT)
        return (
            (value / step).to_integral_value(rounding=ROUND_CEILING) * step
        ).quantize(cls.CENT)

    @classmethod
    def get_step(cls, bidding_round: BiddingRound) -> Decimal:
        return bidding_round.locked_average_bid_rounding or Decimal("0")
