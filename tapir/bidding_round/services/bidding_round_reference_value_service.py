from decimal import Decimal

from tapir.bidding_round.models import BiddingRound
from tapir.bidding_round.services.round_config import RoundPriceInput
from tapir.wirgarten.models import GrowingPeriod, Product
from tapir.wirgarten.service.products import get_product_price


class BiddingRoundReferenceValueService:
    """Reference value per base share, derived from the product price of the period.

    ``BiddingRoundProductPrice.reference_value`` is the amount per base share and
    month. The contract price multiplies it (or the bidder average) with the round's
    product size. The catalog price belongs to the concrete share size, so it is
    normalized with ``ProductPrice.price / ProductPrice.size``.
    """

    @classmethod
    def get_reference_value_per_share(
        cls, product: Product, growing_period: GrowingPeriod, cache: dict
    ) -> Decimal | None:
        product_price = get_product_price(
            product,
            reference_date=growing_period.start_date,
            cache=cache,
        )
        if (
            product_price is None
            or product_price.size is None
            or product_price.size <= 0
        ):
            return None
        return (Decimal(product_price.price) / Decimal(product_price.size)).quantize(
            Decimal("0.01")
        )

    @classmethod
    def get_reference_value(
        cls, bidding_round: BiddingRound, product: Product, cache: dict
    ) -> Decimal | None:
        stored = cls._get_stored_value(bidding_round, product, cache)
        if getattr(bidding_round, "average_bid_locked_at", None) is None:
            live = cls.get_reference_value_per_share(
                product, bidding_round.growing_period, cache
            )
            if live is not None:
                return live
        return stored

    @classmethod
    def _get_stored_value(
        cls, bidding_round: BiddingRound, product: Product, cache: dict
    ) -> Decimal | None:
        cache_key = ("bidding_round_reference_values", bidding_round.id)
        values = cache.get(cache_key)
        if values is None:
            values = {
                price.product_id: price.reference_value
                for price in bidding_round.prices.all()
            }
            cache[cache_key] = values
        return values.get(product.id)

    @classmethod
    def freeze_reference_values(cls, bidding_round: BiddingRound, cache: dict) -> None:
        for price in bidding_round.prices.select_related("product").all():
            live = cls.get_reference_value_per_share(
                price.product, bidding_round.growing_period, cache
            )
            if live is not None and live != price.reference_value:
                price.reference_value = live
                price.save(update_fields=["reference_value", "updated_at"])
        cache.pop(("bidding_round_reference_values", bidding_round.id), None)

    @classmethod
    def resolve_price_inputs(
        cls,
        prices: list[RoundPriceInput],
        growing_period: GrowingPeriod,
        cache: dict,
        bidding_round: BiddingRound | None = None,
    ) -> list[RoundPriceInput]:
        stored_values = {}
        if bidding_round is not None:
            stored_values = {
                price.product_id: price.reference_value
                for price in bidding_round.prices.all()
            }
        products = {
            product.id: product
            for product in Product.objects.filter(
                id__in=[price.product_id for price in prices]
            )
        }
        resolved = []
        for price in prices:
            product = products.get(price.product_id)
            live = (
                cls.get_reference_value_per_share(product, growing_period, cache)
                if product is not None
                else None
            )
            fallback = stored_values.get(price.product_id, price.reference_value)
            resolved.append(
                RoundPriceInput(
                    product_id=price.product_id,
                    reference_value=live if live is not None else fallback,
                    min_amount=price.min_amount,
                    size=price.size,
                )
            )
        return resolved
