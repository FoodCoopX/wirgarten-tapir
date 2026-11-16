import datetime
from decimal import Decimal

from tapir.bidding_round.config import (
    BIDDING_ROUND_PROCEDURE_SIMPLE,
    BIDDING_ROUND_STATUS_ACTIVE,
)
from tapir.bidding_round.models import BiddingRound, BiddingRoundProductPrice
from tapir.bidding_round.services.round_config import (
    BiddingRoundConfigChanges,
    RoundPriceInput,
)
from tapir.bidding_round.tests.factories import (
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.wirgarten.models import GrowingPeriod, Product
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, ProductFactory
from tapir.wirgarten.utils import get_now


def build_end_at(growing_period: GrowingPeriod) -> datetime.datetime:
    return datetime.datetime.combine(
        growing_period.start_date,
        datetime.time(hour=23, minute=59),
        tzinfo=datetime.timezone.utc,
    )


def add_round_price(
    bidding_round: BiddingRound, product: Product | None = None
) -> BiddingRoundProductPrice:
    product = product or ProductFactory.create(type=bidding_round.product_type)
    return BiddingRoundProductPriceFactory.create(
        round=bidding_round,
        product=product,
    )


def create_active_round() -> tuple[BiddingRound, Product]:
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


def build_config_changes(
    bidding_round: BiddingRound, **overrides: object
) -> BiddingRoundConfigChanges:
    prices = [
        RoundPriceInput(
            product_id=price.product_id,
            reference_value=price.reference_value,
            min_amount=price.min_amount,
            size=price.size,
        )
        for price in bidding_round.prices.all()
    ]
    values = {
        "name": bidding_round.name,
        "comment": bidding_round.comment,
        "start_at": bidding_round.start_at,
        "end_at": bidding_round.end_at,
        "product_type_id": bidding_round.product_type_id,
        "target_amount_per_year": bidding_round.target_amount_per_year,
        "prices": prices,
        "bidding_procedure": bidding_round.bidding_procedure,
        "bid_levels": bidding_round.bid_levels,
        "include_auto_renewed": bidding_round.include_auto_renewed,
    }
    values.update(overrides)
    return BiddingRoundConfigChanges(**values)


def create_open_round(
    target_amount_per_year: Decimal = Decimal("1000.00"),
    bidding_procedure: str = BIDDING_ROUND_PROCEDURE_SIMPLE,
    bid_levels: int = 1,
) -> BiddingRound:
    bidding_round = BiddingRoundFactory.create(
        status=BIDDING_ROUND_STATUS_ACTIVE,
        bidding_procedure=bidding_procedure,
        bid_levels=bid_levels,
        start_at=get_now(cache={}) - datetime.timedelta(hours=1),
        end_at=get_now(cache={}) + datetime.timedelta(days=1),
        growing_period=GrowingPeriodFactory.create(),
        target_amount_per_year=target_amount_per_year,
    )
    product = ProductFactory.create(type=bidding_round.product_type)
    BiddingRoundProductPriceFactory.create(
        round=bidding_round,
        product=product,
        reference_value=Decimal("90.00"),
        min_amount=Decimal("70.00"),
    )
    return bidding_round


def get_product_for_round(bidding_round: BiddingRound) -> Product:
    return Product.objects.filter(type_id=bidding_round.product_type_id).first()


def bid_range_payload(
    bidding_round: BiddingRound,
    amounts: tuple[str, str] = ("70.00", "90.00"),
    quantity: int = 1,
) -> dict[str, object]:
    product = get_product_for_round(bidding_round)
    return {
        "product_id": product.id,
        "quantity": quantity,
        "amount_1": amounts[0],
        "amount_2": amounts[1],
        "cancellation_policy_read": True,
        "contract_accepted": True,
        "privacy_policy_read": True,
    }


def bid_payload(
    bidding_round: BiddingRound, amount: str = "80.00", quantity: int = 1
) -> dict[str, object]:
    product = get_product_for_round(bidding_round)
    return {
        "product_id": product.id,
        "quantity": quantity,
        "amount_1": amount,
        "cancellation_policy_read": True,
        "contract_accepted": True,
        "privacy_policy_read": True,
    }
