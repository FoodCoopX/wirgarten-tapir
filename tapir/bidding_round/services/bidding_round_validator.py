import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from tapir.bidding_round.config import (
    BIDDING_ROUND_PROCEDURE_BID_RANGE,
    BIDDING_ROUND_PROCEDURE_SIMPLE,
    BIDDING_ROUND_STATUS_ACTIVE,
)
from tapir.bidding_round.models import BiddingRound
from tapir.bidding_round.services.round_config import (
    BiddingRoundConfigChanges,
    RoundPriceInput,
    price_signature,
    stored_price_signature,
)
from tapir.deliveries.services.subscription_price_type_decider import (
    SubscriptionPricingStrategyDecider,
)
from tapir.wirgarten.models import Product, ProductType


class BiddingRoundValidator:
    @classmethod
    def validate_procedure(cls, bidding_procedure: str, bid_levels: int) -> None:
        if bidding_procedure not in (
            BIDDING_ROUND_PROCEDURE_SIMPLE,
            BIDDING_ROUND_PROCEDURE_BID_RANGE,
        ):
            raise ValidationError(_("Unbekanntes Verfahren."))
        if bid_levels < 1 or bid_levels > 3:
            raise ValidationError(_("Es sind ein bis drei Gebotsstufen erlaubt."))
        if bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE and bid_levels != 2:
            raise ValidationError(
                _("Das Verfahren mit Gebotsspanne verwendet immer zwei Gebotsstufen.")
            )

    @classmethod
    def validate_creation(
        cls,
        end_at: datetime.datetime,
        start_at: datetime.datetime | None = None,
        bidding_procedure: str = BIDDING_ROUND_PROCEDURE_SIMPLE,
        bid_levels: int = 1,
    ) -> None:
        if start_at is not None and start_at > end_at:
            raise ValidationError(
                _("Das Startdatum darf nicht nach dem Enddatum liegen.")
            )
        cls.validate_procedure(bidding_procedure, bid_levels)

    @classmethod
    def validate_product_type(cls, product_type_id: str) -> None:
        product_type = ProductType.objects.filter(id=product_type_id).first()
        if product_type is None:
            raise ValidationError(_("Der Produktanteil existiert nicht."))
        if SubscriptionPricingStrategyDecider.is_price_by_delivery(
            product_type.delivery_cycle
        ):
            raise ValidationError(
                _(
                    "Produktanteile mit Preis pro Lieferung können in der Beitragsrunde nicht verwendet werden."
                )
            )

    @classmethod
    def validate_prices(
        cls,
        prices: list[RoundPriceInput],
        product_type_id: str,
        allow_empty: bool = False,
    ) -> None:
        if not prices:
            if allow_empty:
                return
            raise ValidationError(
                _("Bitte mindestens ein Produkt mit Preis konfigurieren.")
            )
        valid_product_ids = set(
            Product.objects.filter(type_id=product_type_id, deleted=False).values_list(
                "id", flat=True
            )
        )
        for price in prices:
            cls._validate_price(price, valid_product_ids)

    @classmethod
    def _validate_price(
        cls, price: RoundPriceInput, valid_product_ids: set[str]
    ) -> None:
        if not price.product_id:
            raise ValidationError(
                _("Für jeden Preis muss ein Produkt angegeben werden.")
            )
        if price.product_id not in valid_product_ids:
            raise ValidationError(
                _(
                    "Das gewählte Produkt gehört nicht zum Produktanteil der Beitragsrunde."
                )
            )
        cls.validate_non_negative(
            price.reference_value, _("Der Richtwert darf nicht negativ sein.")
        )
        cls.validate_non_negative(
            price.min_amount, _("Der Mindestbetrag darf nicht negativ sein.")
        )
        if price.size is None or price.size <= 0:
            raise ValidationError(_("Die Größe muss größer als 0 sein."))
        if (
            price.reference_value is not None
            and price.min_amount is not None
            and price.min_amount > price.reference_value * price.size
        ):
            raise ValidationError(
                _(
                    "Der Mindestbetrag darf nicht größer als der Richtwert der Anteilsgröße sein."
                )
            )

    @classmethod
    def validate_non_negative(cls, value: Decimal | None, message: str) -> None:
        if value is not None and value < 0:
            raise ValidationError(message)

    @classmethod
    def validate_no_other_active_round(cls, bidding_round: BiddingRound) -> None:
        if (
            BiddingRound.objects.filter(status=BIDDING_ROUND_STATUS_ACTIVE)
            .exclude(pk=bidding_round.pk)
            .exists()
        ):
            raise ValidationError(_("Es ist bereits eine andere Beitragsrunde aktiv."))

    @classmethod
    def validate_update_existing_contracts(cls, value: bool) -> None:
        if not value:
            raise ValidationError(
                _(
                    "Bitte bestätige in der Beitragsrunde, dass existierende Verträge auf das Durchschnittsgebot aktualisiert werden."
                )
            )

    @classmethod
    def validate_config_change(
        cls, bidding_round: BiddingRound, changes: BiddingRoundConfigChanges
    ) -> None:
        cls.validate_update_existing_contracts(changes.update_existing_contracts)
        if changes.start_at > changes.end_at:
            raise ValidationError(
                _("Das Startdatum darf nicht nach dem Enddatum liegen.")
            )
        cls.validate_product_type(changes.product_type_id)
        cls.validate_procedure(changes.bidding_procedure, changes.bid_levels)
        cls.validate_non_negative(
            changes.target_amount_per_year,
            _("Der Zielbetrag pro Jahr darf nicht negativ sein."),
        )
        if not bidding_round.bids.exists():
            return

        sensitive = (
            changes.product_type_id != bidding_round.product_type_id
            or changes.bidding_procedure != bidding_round.bidding_procedure
            or changes.bid_levels != bidding_round.bid_levels
            or changes.target_amount_per_year != bidding_round.target_amount_per_year
            or price_signature(changes.prices) != stored_price_signature(bidding_round)
        )
        if sensitive:
            raise ValidationError(
                _(
                    "Produktanteil und die Werte der Beitragsrunde können nur geändert werden, solange noch keine Gebote abgegeben wurden."
                )
            )
