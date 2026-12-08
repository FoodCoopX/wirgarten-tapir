import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)

from tapir.bidding_round.config import (
    BIDDING_ROUND_PROCEDURE_SIMPLE,
    BIDDING_ROUND_PROCEDURE_BID_RANGE,
    BIDDING_ROUND_STATUS_ACTIVE,
    BIDDING_ROUND_STATUS_CLOSED,
    BIDDING_ROUND_STATUS_CONFIGURATION,
)
from tapir.bidding_round.services.amount_parser import AmountParser
from tapir.bidding_round.services.price_rounding_service import PriceRoundingService
from tapir.bidding_round.models import (
    Bid,
    BiddingRound,
    BiddingRoundProductPrice,
)
from tapir.bidding_round.services.bid_input import BidConsents, BidInput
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
from tapir.bidding_round.services.round_member_effect_service import (
    RoundMemberEffectService,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.deliveries.services.subscription_price_type_decider import (
    SubscriptionPricingStrategyDecider,
)
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.models import (
    GrowingPeriod,
    Member,
    OrderFeedback,
    Product,
    ProductType,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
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
        target_amount_per_year: Decimal | None = None,
        prices: list[RoundPriceInput] | None = None,
        bidding_procedure: str = BIDDING_ROUND_PROCEDURE_SIMPLE,
        bid_levels: int = 1,
        include_auto_renewed: bool = True,
        update_existing_contracts: bool = False,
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
            bidding_procedure=bidding_procedure,
            bid_levels=bid_levels,
            include_auto_renewed=include_auto_renewed,
            update_existing_contracts=update_existing_contracts,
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
            value, _("Das zu deckende Jahresbudget darf nicht negativ sein.")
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
                _(
                    "Vor dem Start der Runde ist ein zu deckendes Jahresbudget erforderlich."
                )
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
        if bidding_round.contracts_created_at is not None or (
            RoundMemberEffectService.has_applied_effects(bidding_round)
        ):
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
        average_bid_rounding=0,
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
        rounding = Decimal(str(average_bid_rounding or 0))
        if rounding < 0 or rounding > Decimal("1"):
            raise ValidationError(
                _("Die Rundungsstufe muss zwischen 0 und 1 Euro liegen.")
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
            if BiddingRoundStatsService.has_bids(locked, cache):
                effective_average = PriceRoundingService.round_up(
                    amounts["bidder_amount_per_share_per_month"], rounding
                )
                locked.locked_average_bid_rounding = rounding
            else:
                effective_average = (
                    BiddingRoundStatsService.get_reference_average_per_share(
                        locked, cache
                    )
                )
                locked.locked_average_bid_rounding = Decimal("0")
            locked.locked_bidder_average_per_share_per_month = max(
                effective_average, Decimal("0.00")
            )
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
            if locked.contracts_created_at is not None or (
                RoundMemberEffectService.has_applied_effects(locked)
            ):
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
            locked.locked_average_bid_rounding = Decimal("0")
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
            if (
                bid_input is not None
                and RoundMemberEffectService.applied_effect(locked_round, member)
                is not None
            ):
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
            amounts_changed = (
                not created
                and bool(values)
                and any(getattr(bid, field) != value for field, value in values.items())
            )
            if entered_by_admin is not None:
                bid.entered_by_admin = entered_by_admin
            if admin_confirmed is not None:
                bid.admin_confirmed = get_now(cache=cache) if admin_confirmed else None
            elif amounts_changed:
                bid.admin_confirmed = None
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
        if bidding_round.contracts_created_at is not None or (
            RoundMemberEffectService.has_applied_effects(bidding_round)
        ):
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
    def get_product_types_for_period(
        cls, growing_period: GrowingPeriod
    ) -> list[ProductType]:
        """Product types connected to the period, regardless of their capacity.

        A capacity of 0 still means the type is connected: the product config
        connects a type to a period by creating the ProductCapacity row, and the
        value itself may not be planned yet.
        """
        return [
            product_type
            for product_type in ProductType.objects.filter(
                productcapacity__period=growing_period
            ).distinct()
            if not SubscriptionPricingStrategyDecider.is_price_by_delivery(
                product_type.delivery_cycle
            )
        ]

    @classmethod
    def save_bid(
        cls,
        member: Member,
        bidding_round: BiddingRound,
        bid_input: BidInput,
        cache: dict,
        send_mail: bool = True,
        consents: BidConsents | None = None,
        feedback: str | None = None,
    ) -> Bid:
        """Writes one bid per member and round.

        There is no row lock: a single bid per member and round means the last
        write wins. Two simultaneous first submits are covered by the unique
        constraint on ``(round, member)``, which ``get_or_create`` handles.
        """
        if not isinstance(member, Member):
            raise ValidationError(_("Nur Mitglieder können ein Gebot abgeben."))
        consents = consents or BidConsents()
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
            if consents.enforce_consents:
                cls._validate_member_consents(
                    member=member,
                    privacy_policy_read=consents.privacy_policy_read,
                    cancellation_policy_read=consents.cancellation_policy_read,
                    contract_accepted=consents.contract_accepted,
                    sepa_allowed=consents.sepa_allowed,
                    iban=consents.iban,
                    cache=cache,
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
            cls._apply_member_consents(
                member=member,
                sepa_allowed=consents.sepa_allowed,
                account_owner=consents.account_owner,
                iban=consents.iban,
                payment_rhythm=consents.payment_rhythm,
                privacy_policy_read=consents.privacy_policy_read,
                cancellation_policy_read=consents.cancellation_policy_read,
                bidding_round=bidding_round,
                cache=cache,
            )
            if feedback:
                OrderFeedback.objects.update_or_create(
                    member=member,
                    bidding_round=bidding_round,
                    defaults={"feedback_text": feedback},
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

    @classmethod
    def _validate_member_consents(
        cls,
        member: Member,
        privacy_policy_read: bool,
        cancellation_policy_read: bool,
        contract_accepted: bool,
        sepa_allowed: bool,
        iban: str | None,
        cache: dict,
    ) -> None:
        if not privacy_policy_read:
            raise ValidationError(_("Die Datenschutzerklärung muss akzeptiert sein."))
        if not cancellation_policy_read:
            raise ValidationError(_("Die Widerrufsbelehrung muss akzeptiert sein."))
        policy_text = get_parameter_value(
            key=ParameterKeys.BESTELLWIZARD_CONTRACT_POLICY_CHECKBOX_TEXT, cache=cache
        )
        if policy_text.strip() and not contract_accepted:
            raise ValidationError(_("Vertragsgrundsätze müssen akzeptiert sein."))
        if sepa_allowed and not (iban or member.iban):
            raise ValidationError(_("Für die SEPA-Zustimmung wird eine IBAN benötigt."))

    @classmethod
    def _apply_member_consents(
        cls,
        member: Member,
        sepa_allowed: bool,
        account_owner: str | None,
        iban: str | None,
        payment_rhythm: str | None,
        privacy_policy_read: bool,
        cancellation_policy_read: bool,
        bidding_round: BiddingRound,
        cache: dict,
    ) -> None:
        now = get_now(cache=cache)
        update_fields = []
        if sepa_allowed:
            if account_owner:
                member.account_owner = account_owner
                update_fields.append("account_owner")
            if iban:
                member.iban = iban
                update_fields.append("iban")
            member.sepa_consent = now
            update_fields.append("sepa_consent")
        if privacy_policy_read:
            member.privacy_consent = now
            update_fields.append("privacy_consent")
        if cancellation_policy_read:
            member.withdrawal_consent = now
            update_fields.append("withdrawal_consent")
        if update_fields:
            member.save(update_fields=update_fields)

        if payment_rhythm:
            if not MemberPaymentRhythmService.is_payment_rhythm_allowed(
                rhythm=payment_rhythm, cache=cache
            ):
                raise ValidationError(_("Ungültiger Zahlungsrhythmus."))
            MemberPaymentRhythmService.assign_payment_rhythm_to_member(
                member=member,
                rhythm=payment_rhythm,
                valid_from=bidding_round.growing_period.start_date,
                cache=cache,
                actor=None,
            )

    @classmethod
    def delete_bid(cls, bid: Bid, cache: dict) -> None:
        if RoundMemberEffectService.applied_effect(bid.round, bid.member) is not None:
            raise ValidationError(
                _(
                    "Gebote können nicht mehr gelöscht werden, nachdem die Verträge erstellt wurden."
                )
            )
        if bid.round.average_bid_locked_at is not None:
            raise ValidationError(
                _(
                    "Gebote können nach dem Fixieren des Durchschnittsgebots nicht mehr gelöscht werden."
                )
            )
        bid.delete()
