import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from tapir.bidding_round.config import (
    BIDDING_ROUND_PROCEDURE_SIMPLE,
    BIDDING_ROUND_PROCEDURE_BID_RANGE,
    BIDDING_ROUND_STATUS_ACTIVE,
    BIDDING_ROUND_STATUS_CLOSED,
    BIDDING_ROUND_STATUS_CONFIGURATION,
)
from tapir.bidding_round.models import (
    Bid,
    BiddingRound,
    BiddingRoundProductPrice,
)
from tapir.bidding_round.services.bid_input import BidInput
from tapir.bidding_round.services.bid_validator import BidValidator
from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.bidding_round.services.bidding_round_validator import BiddingRoundValidator
from tapir.bidding_round.services.round_config import RoundPriceInput
from tapir.wirgarten.models import GrowingPeriod, Member, ProductType
from tapir.wirgarten.utils import get_now


class BiddingRoundService:
    @classmethod
    @transaction.atomic
    def create_round(
        cls,
        growing_period: GrowingPeriod,
        name: str,
        end_at: datetime.datetime,
        cache: dict,
        product_type_id: str,
        start_at: datetime.datetime | None = None,
        comment: str = "",
        target_amount_per_year: Decimal | None = None,
        prices: list[RoundPriceInput] | None = None,
        bidding_procedure: str = BIDDING_ROUND_PROCEDURE_SIMPLE,
        bid_levels: int = 1,
        include_auto_renewed: bool = True,
    ) -> BiddingRound:
        BiddingRoundValidator.validate_product_type(product_type_id)
        BiddingRoundValidator.validate_procedure(bidding_procedure, bid_levels)
        if prices is not None:
            prices = BiddingRoundReferenceValueService.resolve_price_inputs(
                prices, growing_period, cache
            )
            BiddingRoundValidator.validate_prices(prices, product_type_id)
        bidding_round = BiddingRound.objects.create(
            growing_period=growing_period,
            name=name,
            product_type_id=product_type_id,
            start_at=start_at or get_now(cache=cache),
            end_at=end_at,
            comment=comment,
            bidding_procedure=bidding_procedure,
            bid_levels=bid_levels,
            include_auto_renewed=include_auto_renewed,
        )
        cls._apply_target_amount_per_year(bidding_round, target_amount_per_year)
        if prices is not None:
            cls.save_prices(bidding_round, prices)

        return bidding_round

    @classmethod
    def _apply_target_amount_per_year(
        cls, bidding_round: BiddingRound, value: Decimal | None
    ) -> None:
        if value is None:
            return
        BiddingRoundValidator.validate_non_negative(
            value, _("Der Zielbetrag pro Jahr darf nicht negativ sein.")
        )
        bidding_round.target_amount_per_year = value
        bidding_round.save(update_fields=["target_amount_per_year", "updated_at"])

    @classmethod
    def save_prices(
        cls, bidding_round: BiddingRound, prices: list[RoundPriceInput]
    ) -> None:
        """Replaces the round's price rows with already validated values.

        The caller validates the new values first. The old rows are deleted before
        the new rows are inserted, so the unique product constraint cannot collide.
        """
        if not prices:
            return
        rows_by_product_id = {
            price.product_id: BiddingRoundProductPrice(
                round=bidding_round,
                product_id=price.product_id,
                reference_value=price.reference_value,
                min_amount=price.min_amount,
                size=price.size,
            )
            for price in prices
        }
        bidding_round.prices.all().delete()
        BiddingRoundProductPrice.objects.bulk_create(rows_by_product_id.values())

    @classmethod
    @transaction.atomic
    def start_round(cls, bidding_round: BiddingRound, cache: dict) -> BiddingRound:
        if bidding_round.status != BIDDING_ROUND_STATUS_CONFIGURATION:
            raise ValidationError(
                _("Nur Beitragsrunden im Status Konfiguration können gestartet werden.")
            )
        if bidding_round.target_amount_per_year is None:
            raise ValidationError(
                _("Vor dem Start der Runde ist ein Zielbetrag pro Jahr erforderlich.")
            )
        if not bidding_round.prices.filter(size__gt=0).exists():
            raise ValidationError(
                _(
                    "Vor dem Start der Runde muss mindestens ein Produkt mit Preis und Größe konfiguriert sein."
                )
            )
        BiddingRoundValidator.validate_no_other_active_round(bidding_round)
        bidding_round.status = BIDDING_ROUND_STATUS_ACTIVE
        bidding_round.save()
        return bidding_round

    @classmethod
    @transaction.atomic
    def close_round(cls, bidding_round: BiddingRound, cache: dict) -> BiddingRound:
        if bidding_round.status != BIDDING_ROUND_STATUS_ACTIVE:
            raise ValidationError(
                _("Nur aktive Beitragsrunden können geschlossen werden.")
            )
        bidding_round.status = BIDDING_ROUND_STATUS_CLOSED
        bidding_round.save()
        return bidding_round

    @classmethod
    @transaction.atomic
    def reopen_round(cls, bidding_round: BiddingRound, cache: dict) -> BiddingRound:
        if bidding_round.status != BIDDING_ROUND_STATUS_CLOSED:
            raise ValidationError(
                _("Nur geschlossene Beitragsrunden können wieder geöffnet werden.")
            )
        if bidding_round.contracts_created_at is not None:
            raise ValidationError(
                _(
                    "Eine Beitragsrunde kann nicht wieder geöffnet werden, sobald Verträge erstellt wurden."
                )
            )
        BiddingRoundValidator.validate_no_other_active_round(bidding_round)
        bidding_round.status = BIDDING_ROUND_STATUS_ACTIVE
        bidding_round.save()
        return bidding_round

    @classmethod
    @transaction.atomic
    def delete_round(cls, bidding_round: BiddingRound, cache: dict) -> None:
        if bidding_round.status not in (
            BIDDING_ROUND_STATUS_CONFIGURATION,
            BIDDING_ROUND_STATUS_CLOSED,
        ):
            raise ValidationError(
                _(
                    "Beitragsrunden können nur im Status Konfiguration oder Abgeschlossen gelöscht werden."
                )
            )
        if bidding_round.contracts_created_at is not None:
            raise ValidationError(
                _(
                    "Die Beitragsrunde kann nicht gelöscht werden, sobald Verträge erstellt wurden."
                )
            )
        bidding_round.delete()

    @classmethod
    @classmethod
    def get_current_open_round(cls, cache: dict) -> BiddingRound | None:
        now = get_now(cache=cache)
        return BiddingRound.objects.filter(
            start_at__lte=now,
            status=BIDDING_ROUND_STATUS_ACTIVE,
            end_at__gte=now,
        ).first()

    @classmethod
    def get_product_types_with_capacity_for_period(
        cls, growing_period: GrowingPeriod
    ) -> list[ProductType]:
        return list(
            ProductType.objects.filter(
                productcapacity__period=growing_period,
                productcapacity__capacity__gt=0,
            ).distinct()
        )

    @classmethod
    def save_bid(
        cls,
        member: Member,
        bidding_round: BiddingRound,
        bid_input: BidInput,
        cache: dict,
    ) -> Bid:
        """Writes one bid per member and round.

        There is no row lock: a single bid per member and round means the last
        write wins. Two simultaneous first submits are covered by the unique
        constraint on ``(round, member)``, which ``get_or_create`` handles.
        """
        bid_input = BidValidator.validate(bidding_round, bid_input, cache=cache)
        values = {
            "product_id": bid_input.product_id,
            "quantity": bid_input.quantity,
            "amount_1": bid_input.amount_1,
            "amount_2": bid_input.amount_2,
            "amount_3": bid_input.amount_3,
        }
        with transaction.atomic():
            bid, created = Bid.objects.get_or_create(
                member=member, round=bidding_round, defaults=values
            )
            if not created:
                for field, value in values.items():
                    setattr(bid, field, value)
                bid.save(
                    update_fields=[
                        "product",
                        "quantity",
                        "amount_1",
                        "amount_2",
                        "amount_3",
                        "updated_at",
                    ]
                )
        return bid
