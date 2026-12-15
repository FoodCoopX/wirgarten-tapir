from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.bidding_round.config import BIDDING_ROUND_STATUS_ACTIVE
from tapir.bidding_round.models import BiddingRound
from tapir.wirgarten.models import Product
from tapir.wirgarten.service.products import (
    get_next_product_price_change_date,
    get_product_price,
)


class BiddingRoundProductPriceLockService:
    """Locks the product price and size while a round for its product type is active.

    The reference value of a round is derived from ``price / size`` of the product
    price of the growing period. Changing either value while the round is active
    would move that reference value, so both stay unchanged until the round ends.
    """

    PRICE_LOCKED_MESSAGE = (
        "Für diese Vertragsperiode läuft eine Beitragsrunde. Preis und "
        "Produktgröße können nicht geändert werden, weil sie den Richtwert der "
        "Runde bilden."
    )

    @classmethod
    def get_active_round(
        cls, product: Product, growing_period_id: str | None
    ) -> BiddingRound | None:
        if growing_period_id is None:
            return None
        return BiddingRound.objects.filter(
            growing_period_id=growing_period_id,
            product_type_id=product.type_id,
            status=BIDDING_ROUND_STATUS_ACTIVE,
        ).first()

    @classmethod
    def is_locked(cls, product: Product, growing_period_id: str | None) -> bool:
        return cls.get_active_round(product, growing_period_id) is not None

    @classmethod
    def validate_price_change(
        cls,
        product: Product,
        growing_period_id: str | None,
        price: Decimal,
        size: Decimal,
    ):
        if not cls.is_locked(product, growing_period_id):
            return

        price_change_date = get_next_product_price_change_date(growing_period_id)
        current_price = get_product_price(
            product, reference_date=price_change_date, cache={}
        )

        if (
            current_price is None
            or Decimal(str(price)) != current_price.price
            or Decimal(str(size)) != current_price.size
        ):
            raise ValidationError(cls.PRICE_LOCKED_MESSAGE)
