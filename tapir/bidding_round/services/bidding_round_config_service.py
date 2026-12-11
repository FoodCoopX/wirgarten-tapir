from dataclasses import replace

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from tapir.bidding_round.models import BiddingRound
from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.services.bidding_round_validator import BiddingRoundValidator
from tapir.bidding_round.services.round_member_effect_service import (
    RoundMemberEffectService,
)
from tapir.bidding_round.services.round_config import (
    BiddingRoundConfigChanges,
    price_signature,
    stored_price_signature,
)


class BiddingRoundConfigService:
    @classmethod
    def update_round_config(
        cls,
        bidding_round: BiddingRound,
        changes: BiddingRoundConfigChanges,
        cache: dict,
    ) -> BiddingRound:
        if bidding_round.contracts_created_at is not None:
            raise ValidationError(
                _(
                    "Die Beitragsrunde kann nach der Vertragserstellung nicht mehr geändert werden."
                )
            )
        if RoundMemberEffectService.has_applied_effects(bidding_round):
            raise ValidationError(
                _(
                    "Die Beitragsrunde kann nach der Vertragserstellung nicht mehr geändert werden."
                )
            )
        changes = replace(
            changes,
            prices=BiddingRoundReferenceValueService.resolve_price_inputs(
                changes.prices,
                bidding_round.growing_period,
                cache,
                bidding_round=bidding_round,
            ),
        )
        BiddingRoundValidator.validate_config_change(bidding_round, changes)
        BiddingRoundValidator.validate_prices(
            changes.prices,
            changes.product_type_id,
            allow_empty=bidding_round.prices.exists(),
        )
        return cls._apply_round_config_change(bidding_round, changes, cache)

    @classmethod
    @transaction.atomic
    def _apply_round_config_change(
        cls,
        bidding_round: BiddingRound,
        changes: BiddingRoundConfigChanges,
        cache: dict,
    ) -> BiddingRound:
        if changes.product_type_id != bidding_round.product_type_id:
            bidding_round.prices.all().delete()
        bidding_round.name = changes.name
        bidding_round.comment = changes.comment
        bidding_round.start_at = changes.start_at
        bidding_round.end_at = changes.end_at
        bidding_round.bidding_procedure = changes.bidding_procedure
        bidding_round.bid_levels = changes.bid_levels
        bidding_round.include_auto_renewed = changes.include_auto_renewed
        bidding_round.product_type_id = changes.product_type_id
        bidding_round.target_amount_per_year = changes.target_amount_per_year
        bidding_round.save()

        if price_signature(changes.prices) != stored_price_signature(bidding_round):
            BiddingRoundService.save_prices(bidding_round, changes.prices)

        return bidding_round
