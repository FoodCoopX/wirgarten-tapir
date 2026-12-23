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
    """Locks the product price while a round for its product type is active.

    The reference value of a round is the product price of the growing period, so
    changing the price while the round is active would move it. The share size stays
    editable: it only counts capacity, and the round keeps its own copy.
    """

    PRICE_LOCKED_MESSAGE = (
        "Für diese Vertragsperiode läuft eine Beitragsrunde. Der Preis kann nicht "
        "geändert werden, weil er den Richtwert der Runde bildet."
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
    ):
        if not cls.is_locked(product, growing_period_id):
            return

        price_change_date = get_next_product_price_change_date(growing_period_id)
        current_price = get_product_price(
            product, reference_date=price_change_date, cache={}
        )

        if current_price is None or Decimal(str(price)) != current_price.price:
            raise ValidationError(cls.PRICE_LOCKED_MESSAGE)
