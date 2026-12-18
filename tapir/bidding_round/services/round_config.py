import datetime
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from tapir.bidding_round.models import BiddingRound
from tapir.bidding_round.services.amount_parser import AmountParser

PriceSignature = dict[str, tuple[Decimal | None, Decimal | None, Decimal | None]]


@dataclass(frozen=True)
class RoundPriceInput:
    product_id: str
    reference_value: Decimal | None
    min_amount: Decimal | None
    size: Decimal | None

    @classmethod
    def from_mapping(cls, payload: Mapping[str, object]) -> "RoundPriceInput":
        return cls(
            product_id=str(payload.get("product_id") or ""),
            reference_value=AmountParser.parse_optional(payload.get("reference_value")),
            min_amount=AmountParser.parse_optional(payload.get("min_amount")),
            size=AmountParser.parse_optional(payload.get("size")),
        )


@dataclass(frozen=True)
class BiddingRoundConfigChanges:
    name: str
    comment: str
    start_at: datetime.datetime
    end_at: datetime.datetime
    product_type_id: str
    target_amount_per_year: Decimal | None
    prices: list[RoundPriceInput]
    bidding_procedure: str
    bid_levels: int
    include_auto_renewed: bool


def price_signature(prices: Iterable[RoundPriceInput]) -> PriceSignature:
    return {
        price.product_id: (
            price.reference_value,
            price.min_amount,
            price.size,
        )
        for price in prices
    }


def stored_price_signature(bidding_round: BiddingRound) -> PriceSignature:
    return {
        price.product_id: (
            price.reference_value,
            price.min_amount,
            price.size,
        )
        for price in bidding_round.prices.all()
    }
