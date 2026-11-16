import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)

from tapir.bidding_round.services.amount_parser import AmountParser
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
from tapir.bidding_round.services.bidding_round_mail_token_builder import (
    BiddingRoundMailTokenBuilder,
)
from tapir.bidding_round.services.bidding_round_stats_service import (
    BiddingRoundStatsService,
)
from tapir.bidding_round.services.bidding_round_financing_service import (
    BiddingRoundFinancingService,
)
from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.bidding_round.services.bidding_round_validator import BiddingRoundValidator
from tapir.bidding_round.services.round_config import RoundPriceInput
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.models import GrowingPeriod, Member, Product, ProductType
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
    def lock_average_bid(
        cls,
        bidding_round: BiddingRound,
        position,
        surcharge_percent,
        surcharge_on_bids,
        surcharge_on_average,
        average_bid_offset=0,
        cache: dict = None,
    ) -> BiddingRound:
        if bidding_round.status != BIDDING_ROUND_STATUS_CLOSED:
            raise ValidationError(
                _(
                    "Das durchschnittliche Gebot kann erst nach Ende der Beitragsrunde fixiert werden."
                )
            )

        surcharge = Decimal(str(surcharge_percent or 0))
        if surcharge < 0 or surcharge > 100:
            raise ValidationError(
                _("Der Aufschlag muss zwischen 0 und 100 Prozent liegen.")
            )
        offset = Decimal(str(average_bid_offset or 0))
        if offset < Decimal("-0.75") or offset > Decimal("1.00"):
            raise ValidationError(
                _("Der Auf- oder Abschlag muss zwischen -0,75 und 1,00 Euro liegen.")
            )
        if offset % Decimal("0.25") != 0:
            raise ValidationError(
                _(
                    "Der Auf- oder Abschlag muss in 0,25-Euro-Schritten angegeben werden."
                )
            )
        position = BiddingRoundStatsService.clamp_position(Decimal(str(position)))
        with transaction.atomic():
            locked = BiddingRound.objects.select_for_update().get(pk=bidding_round.pk)
            if locked.average_bid_locked_at is not None:
                raise ValidationError(
                    _("Das durchschnittliche Gebot ist bereits fixiert.")
                )
            amounts = BiddingRoundFinancingService.build_locked_average_bid(
                bidding_round=locked,
                position=position,
                surcharge_percent=surcharge,
                surcharge_on_bids=bool(surcharge_on_bids),
                surcharge_on_average=bool(surcharge_on_average),
                cache=cache,
            )
            BiddingRoundReferenceValueService.freeze_reference_values(locked, cache)
            locked.average_bid_locked_at = get_now(cache=cache)
            locked.locked_bid_range_position = position
            locked.locked_surcharge_percent = surcharge
            locked.locked_surcharge_on_bids = bool(surcharge_on_bids)
            locked.locked_surcharge_on_average = bool(surcharge_on_average)
            effective_average = (
                amounts["bidder_amount_per_share_per_month"] + offset
            ).quantize(Decimal("0.01"))
            locked.locked_bidder_average_per_share_per_month = max(
                effective_average, Decimal("0.00")
            )
            locked.locked_average_bid_offset = offset
            locked.save()
        bidding_round.refresh_from_db()
        return bidding_round

    @classmethod
    def unlock_average_bid(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> BiddingRound:
        with transaction.atomic():
            locked = BiddingRound.objects.select_for_update().get(pk=bidding_round.pk)
            if locked.average_bid_locked_at is None:
                raise ValidationError(
                    _("Das durchschnittliche Gebot ist nicht fixiert.")
                )
            if locked.contracts_created_at is not None:
                raise ValidationError(
                    _(
                        "Das durchschnittliche Gebot kann nach der Vertragserzeugung nicht mehr freigegeben werden."
                    )
                )
            locked.average_bid_locked_at = None
            locked.locked_bid_range_position = None
            locked.locked_surcharge_percent = Decimal("0")
            locked.locked_surcharge_on_bids = False
            locked.locked_surcharge_on_average = False
            locked.locked_bidder_average_per_share_per_month = None
            locked.locked_average_bid_offset = Decimal("0")
            locked.save()
        bidding_round.refresh_from_db()
        return bidding_round

    @classmethod
    def confirm_bids(cls, bidding_round: BiddingRound, bid_ids, cache: dict) -> int:
        bids = bidding_round.bids.all()
        if bid_ids:
            bids = bids.filter(id__in=bid_ids)
        return bids.update(admin_confirmed=get_now(cache=cache))

    @classmethod
    def save_admin_bid(
        cls,
        bidding_round: BiddingRound,
        member: Member,
        cache: dict,
        bid_input: BidInput | None = None,
        entered_by_admin: bool | None = None,
        admin_confirmed: bool | None = None,
    ) -> Bid:
        """Creates or updates a bid on behalf of a member."""
        with transaction.atomic():
            locked_round = BiddingRound.objects.select_for_update().get(
                pk=bidding_round.pk
            )
            if locked_round.average_bid_locked_at is not None:
                raise ValidationError(
                    _(
                        "Gebote können nach dem Fixieren des Durchschnittsgebots nicht mehr geändert werden."
                    )
                )
            if locked_round.contracts_created_at is not None and bid_input is not None:
                raise ValidationError(
                    _(
                        "Gebote können nach der Vertragserzeugung nicht mehr geändert werden."
                    )
                )
            values = {}
            if bid_input is not None:
                bid_input = BidValidator.validate_admin_edit(
                    locked_round, bid_input, cache=cache
                )
                values = {
                    "product_id": bid_input.product_id,
                    "quantity": bid_input.quantity,
                    "amount_1": bid_input.amount_1,
                    "amount_2": bid_input.amount_2,
                    "amount_3": bid_input.amount_3,
                }

            bid, created = Bid.objects.get_or_create(
                member=member, round=locked_round, defaults=values
            )
            if entered_by_admin is not None:
                bid.entered_by_admin = entered_by_admin
            if admin_confirmed is not None:
                bid.admin_confirmed = get_now(cache=cache) if admin_confirmed else None
            if not created:
                for field, value in values.items():
                    setattr(bid, field, value)
            bid.save()
        return bid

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
        send_mail: bool = True,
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
            if bidding_round.average_bid_locked_at is not None:
                raise ValidationError(
                    _(
                        "Gebote können nach dem Fixieren des Durchschnittsgebots nicht mehr geändert werden."
                    )
                )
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

        if send_mail:
            TransactionalTrigger.fire_action(
                trigger_data=TransactionalTriggerData(
                    key=(
                        Events.BIDDING_ROUND_BID_RECEIVED
                        if created
                        else Events.BIDDING_ROUND_BID_UPDATED
                    ),
                    recipient_id_in_base_queryset=member.id,
                    token_data=BiddingRoundMailTokenBuilder.build_bid_tokens(
                        bid, cache=cache
                    ),
                )
            )
        return bid
