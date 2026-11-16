import datetime
import random
from decimal import Decimal

from tapir.bidding_round.config import (
    BIDDING_ROUND_PROCEDURE_BID_RANGE,
    BIDDING_ROUND_PROCEDURE_SIMPLE,
)
from tapir.bidding_round.models import BiddingRound
from tapir.bidding_round.services.bid_input import BidInput
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.services.product_size_service import ProductSizeService
from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.bidding_round.services.round_config import RoundPriceInput
from tapir.configuration.models import TapirParameter
from tapir.utils.services.test_data_generation.constants import (
    HARVEST_SHARE_PRODUCT_TYPE_NAME,
)
from tapir.wirgarten.models import (
    GrowingPeriod,
    Member,
    Product,
    ProductType,
    Subscription,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_now, get_today

REFERENCE_VALUE_PER_SIZE = Decimal("80.00")
MIN_AMOUNT_BELOW_REFERENCE_PRICE = Decimal("20.00")
TARGET_COVERAGE_RATIO = Decimal("0.91")
BID_RANGE_TARGET_RATIOS = {
    1: Decimal("0.81"),
    2: Decimal("1.01"),
}
SIMPLE_LEVEL_TARGET_RATIOS = {
    1: Decimal("0.81"),
    2: Decimal("0.91"),
    3: Decimal("1.09"),
}
BIDDER_RATIO = 0.6
BID_FACTOR_RANGE = (0.85, 1.15)


class BiddingRoundGenerator:
    """Creates the demo rounds for the next growing period.

    An active BIDDING_ROUND_PROCEDURE_SIMPLE round shows the reference value scaled by
    the share size; about 60 % of the members with an active harvest share
    subscription bid, with a small random factor, and the target is derived so the
    evaluation shows about 91 % coverage. Two closed rounds reuse the same bidders:
    a bid range with two amounts (81 % green, 101 % red) and a simple round with
    three levels (81/91/109 %). Every generated amount is clamped to the product's
    minimum amount, so the demo data passes the bid validation of the rounds.
    """

    @classmethod
    def generate_bidding_round(cls, cache=None):
        cache = cache or {}

        for key in (
            ParameterKeys.BIDDING_ROUND_ENABLED,
            ParameterKeys.BIDDING_ROUND_URL_ENABLED,
        ):
            TapirParameter.objects.filter(key=key).update(value=True)

        today = get_today(cache=cache)
        now = get_now(cache=cache)
        growing_period = (
            GrowingPeriod.objects.filter(start_date__gt=today)
            .order_by("start_date")
            .first()
            or GrowingPeriod.objects.order_by("start_date").last()
        )
        current_period = (
            GrowingPeriod.objects.filter(start_date__lte=today, end_date__gte=today)
            .order_by("start_date")
            .first()
        )
        product_type = ProductType.objects.filter(
            name=HARVEST_SHARE_PRODUCT_TYPE_NAME
        ).first()
        if growing_period is None or current_period is None or product_type is None:
            return None

        products = list(Product.objects.filter(type=product_type, deleted=False))
        if not products:
            return None

        subscriptions_by_member_id = {}
        for subscription in Subscription.objects.filter(
            period=current_period,
            product__type=product_type,
            cancellation_ts__isnull=True,
        ).select_related("product"):
            subscriptions_by_member_id.setdefault(subscription.member_id, subscription)
        if not subscriptions_by_member_id:
            return None

        random.seed("bidding_round")
        bidders = [
            Member.objects.get(id=member_id)
            for member_id in subscriptions_by_member_id
            if random.random() < BIDDER_RATIO
        ]

        reference_by_product_id = {}
        min_amount_by_product_id = {}
        prices = []
        for product in products:
            size = cls._get_size_or_one(product, growing_period, cache)
            reference = BiddingRoundReferenceValueService.get_reference_value_per_share(
                product, growing_period, cache
            )
            if reference is None:
                reference = (REFERENCE_VALUE_PER_SIZE * size).quantize(Decimal("0.01"))
            reference_by_product_id[product.id] = reference
            min_amount = max(
                Decimal("0.00"),
                (
                    (reference * size).quantize(Decimal("0.01"))
                    - MIN_AMOUNT_BELOW_REFERENCE_PRICE
                ).quantize(Decimal("0.01")),
            )
            min_amount_by_product_id[product.id] = min_amount
            prices.append(
                RoundPriceInput(
                    product_id=product.id,
                    reference_value=reference,
                    min_amount=min_amount,
                    size=size,
                )
            )

        assignments = []
        for member in bidders:
            subscription = subscriptions_by_member_id[member.id]
            product = subscription.product
            size = cls._get_size_or_one(product, growing_period, cache)
            factor = Decimal(str(round(random.uniform(*BID_FACTOR_RANGE), 3)))
            amount = cls._bid_amount(
                reference_by_product_id[product.id],
                size,
                factor,
                min_amount_by_product_id[product.id],
            )
            assignments.append((member, product, subscription.quantity, amount))

        reached_per_year = sum(
            (amount * quantity * 12 for _, _, quantity, amount in assignments),
            Decimal("0"),
        )
        target_amount_per_year = (reached_per_year / TARGET_COVERAGE_RATIO).quantize(
            Decimal("0.01")
        )

        for suffix, procedure, bid_levels in (
            ("Gebotsspanne", BIDDING_ROUND_PROCEDURE_BID_RANGE, 2),
            ("Stufen", BIDDING_ROUND_PROCEDURE_SIMPLE, 3),
        ):
            cls._create_closed_round(
                growing_period=growing_period,
                name=f"Beitragsrunde {growing_period.start_date.year} - {suffix}",
                start_at=now - datetime.timedelta(days=1),
                end_at=now + datetime.timedelta(days=30),
                product_type_id=product_type.id,
                target_amount_per_year=target_amount_per_year,
                prices=prices,
                assignments=assignments,
                bidding_procedure=procedure,
                bid_levels=bid_levels,
                cache=cache,
            )

        bidding_round = BiddingRoundService.create_round(
            growing_period=growing_period,
            name=f"Beitragsrunde {growing_period.start_date.year}",
            start_at=now - datetime.timedelta(days=1),
            end_at=now + datetime.timedelta(days=30),
            product_type_id=product_type.id,
            target_amount_per_year=target_amount_per_year,
            prices=prices,
            cache=cache,
        )
        BiddingRoundService.start_round(bidding_round, cache=cache)

        for member, product, quantity, amount in assignments:
            BiddingRoundService.save_bid(
                member,
                bidding_round,
                BidInput(
                    product_id=product.id,
                    quantity=quantity,
                    amount_1=amount,
                ),
                cache=cache,
            )

        return bidding_round

    @classmethod
    def _bid_amount(
        cls,
        reference: Decimal,
        size: Decimal,
        factor: Decimal,
        min_amount: Decimal | None,
    ) -> Decimal:
        amount = (reference * size * factor).quantize(Decimal("0.01"))
        if min_amount is None:
            return amount
        return max(amount, min_amount)

    @classmethod
    def _get_size_or_one(
        cls, product: Product, growing_period: GrowingPeriod, cache: dict
    ) -> Decimal:
        size = ProductSizeService.get_size(product, growing_period, cache)
        return size if size is not None else Decimal("1")

    @classmethod
    def _level_amounts(cls, amount: Decimal, bidding_procedure: str) -> list[Decimal]:
        if bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            ratios = BID_RANGE_TARGET_RATIOS
            levels = (1, 2)
        else:
            ratios = SIMPLE_LEVEL_TARGET_RATIOS
            levels = (1, 2, 3)
        return [
            (amount * ratios[level] / TARGET_COVERAGE_RATIO).quantize(Decimal("0.01"))
            for level in levels
        ]

    @classmethod
    def _create_closed_round(
        cls,
        *,
        growing_period: GrowingPeriod,
        name: str,
        start_at: datetime.datetime,
        end_at: datetime.datetime,
        product_type_id: str,
        target_amount_per_year: Decimal,
        prices: list[RoundPriceInput],
        assignments: list[tuple[Member, Product, int, Decimal]],
        bidding_procedure: str,
        bid_levels: int,
        cache: dict,
    ) -> BiddingRound:
        bidding_round = BiddingRoundService.create_round(
            growing_period=growing_period,
            name=name,
            start_at=start_at,
            end_at=end_at,
            product_type_id=product_type_id,
            target_amount_per_year=target_amount_per_year,
            prices=prices,
            bidding_procedure=bidding_procedure,
            bid_levels=bid_levels,
            cache=cache,
        )
        BiddingRoundService.start_round(bidding_round, cache=cache)

        min_amount_by_product_id = {
            price.product_id: price.min_amount or Decimal("0")
            for price in bidding_round.prices.all()
        }
        for member, product, quantity, amount in assignments:
            min_amount = min_amount_by_product_id[product.id]
            level_amounts = tuple(
                max(level_amount, min_amount)
                for level_amount in cls._level_amounts(amount, bidding_procedure)
            )
            BiddingRoundService.save_bid(
                member,
                bidding_round,
                BidInput(
                    product_id=product.id,
                    quantity=quantity,
                    amount_1=level_amounts[0],
                    amount_2=level_amounts[1],
                    amount_3=(level_amounts[2] if len(level_amounts) > 2 else None),
                ),
                cache=cache,
            )

        BiddingRoundService.close_round(bidding_round, cache=cache)
        return bidding_round
