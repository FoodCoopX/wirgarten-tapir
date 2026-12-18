from decimal import Decimal, InvalidOperation

from django.db.models import QuerySet

from django.utils.translation import gettext_lazy as _

from tapir.associations.models import AssociationMembershipType
from tapir.associations.services.association_membership_price_type_getter import (
    AssociationMembershipTypePriceGetter,
)
from tapir.bidding_round.config import BIDDING_ROUND_PROCEDURE_BID_RANGE
from tapir.bidding_round.models import (
    Bid,
    BiddingRound,
    BiddingRoundCreatedSubscription,
    BiddingRoundProductPrice,
)
from tapir.bidding_round.services.bidding_round_contract_row_service import (
    BiddingRoundContractRowService,
)
from tapir.bidding_round.services.bidding_round_delivery_charge_service import (
    BiddingRoundDeliveryChargeService,
)
from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.bidding_round.services.bidding_round_view_service import (
    BiddingRoundViewService,
)
from tapir.bidding_round.services.product_size_service import ProductSizeService
from tapir.configuration.parameter import get_parameter_value
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.subscriptions.services.automatic_subscription_renewal_service import (
    AutomaticSubscriptionRenewalService,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_from_cache_or_compute
from tapir.wirgarten.models import (
    Member,
    PickupLocation,
    PickupLocationCapability,
    Product,
    Subscription,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import legal_status_is_association

BID_RANGE_POSITION_MIN = Decimal("0")
BID_RANGE_POSITION_MAX = Decimal("100")
COVERAGE_STATUS_GREEN_PERCENT = 100.0
COVERAGE_STATUS_YELLOW_PERCENT = 90.0
RECOMMENDED_COVERAGE_PERCENT = 90.0
LEVEL_KEYS = {1: "green", 2: "yellow", 3: "red"}
BID_RANGE_LEVEL_KEYS = {1: "green", 2: "red"}

from tapir.bidding_round.services.bidding_round_bid_amount_service import (
    BiddingRoundBidAmountService,
)
from tapir.bidding_round.services.bidding_round_auto_renewed_service import (
    BiddingRoundAutoRenewedService,
)
from tapir.bidding_round.services.bidding_round_financing_service import (
    BiddingRoundFinancingService,
)
from tapir.bidding_round.services.bidding_round_evaluation_service import (
    BiddingRoundEvaluationService,
)


class BiddingRoundStatsService:
    """Entry point for the bidding round statistics."""

    @classmethod
    def get_target_per_year(cls, bidding_round: BiddingRound) -> Decimal:
        return BiddingRoundFinancingService.get_target_per_year(bidding_round)

    @classmethod
    def get_level_position(cls, level: int, bidding_round: BiddingRound) -> Decimal:
        return BiddingRoundBidAmountService.get_level_position(level, bidding_round)

    @classmethod
    def clamp_position(cls, position: Decimal) -> Decimal:
        return BiddingRoundBidAmountService.clamp_position(position)

    @classmethod
    def get_default_position(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        return BiddingRoundFinancingService.get_default_position(bidding_round, cache)

    @classmethod
    def get_amount_for_position(cls, bid: Bid, position: Decimal) -> Decimal:
        return BiddingRoundBidAmountService.get_amount_for_position(bid, position)

    @classmethod
    def get_surcharge_factor(cls, bidding_round: BiddingRound) -> Decimal:
        return BiddingRoundBidAmountService.get_surcharge_factor(bidding_round)

    @classmethod
    def get_effective_amount(cls, bid: Bid, position: Decimal) -> Decimal:
        return BiddingRoundBidAmountService.get_effective_amount(bid, position)

    @classmethod
    def build_locked_average_bid(
        cls,
        bidding_round,
        position,
        surcharge_percent,
        surcharge_on_bids,
        surcharge_on_average,
        cache,
    ) -> dict:
        return BiddingRoundFinancingService.build_locked_average_bid(
            bidding_round,
            position,
            surcharge_percent,
            surcharge_on_bids,
            surcharge_on_average,
            cache,
        )

    @staticmethod
    def get_counting_amount(bid: Bid) -> Decimal:
        return BiddingRoundBidAmountService.get_counting_amount(bid)

    @classmethod
    def get_reached_per_year(
        cls,
        bidding_round,
        position=None,
        *,
        cache: dict,
        include_auto_renewed: bool | None = None
    ) -> Decimal:
        return BiddingRoundFinancingService.get_reached_per_year(
            bidding_round,
            position,
            cache=cache,
            include_auto_renewed=include_auto_renewed,
        )

    @classmethod
    def get_product_size(
        cls, product: Product, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        return BiddingRoundBidAmountService.get_product_size(
            product, bidding_round, cache
        )

    @classmethod
    def get_auto_renewed_subscriptions(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> list:
        return BiddingRoundAutoRenewedService.get_auto_renewed_subscriptions(
            bidding_round, cache
        )

    @classmethod
    def get_auto_renewed_by_member(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> dict:
        return BiddingRoundAutoRenewedService.get_auto_renewed_by_member(
            bidding_round, cache
        )

    @classmethod
    def get_auto_renewed_per_year(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        return BiddingRoundAutoRenewedService.get_auto_renewed_per_year(
            bidding_round, cache
        )

    @classmethod
    def get_reference_value(
        cls, bidding_round: BiddingRound, product: Product, cache: dict
    ) -> Decimal:
        return BiddingRoundAutoRenewedService.get_reference_value(
            bidding_round, product, cache
        )

    @classmethod
    def has_bids(cls, bidding_round: BiddingRound, cache: dict) -> bool:
        return BiddingRoundFinancingService.has_bids(bidding_round, cache)

    @classmethod
    def get_reference_average_per_capacity_share(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        return BiddingRoundFinancingService.get_reference_average_per_capacity_share(
            bidding_round, cache
        )

    @classmethod
    def get_non_bidder_factor(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        return BiddingRoundFinancingService.get_non_bidder_factor(bidding_round, cache)

    @classmethod
    def get_non_bidder_price_per_share(
        cls, bidding_round: BiddingRound, product: Product, cache: dict
    ) -> Decimal:
        return BiddingRoundFinancingService.get_non_bidder_price_per_share(
            bidding_round, product, cache
        )

    @classmethod
    def build_extra_positions(cls, bidding_round, cache) -> dict:
        return BiddingRoundFinancingService.build_extra_positions(bidding_round, cache)

    @classmethod
    def get_coverage_percent(
        cls,
        bidding_round,
        position=None,
        *,
        cache: dict,
        include_auto_renewed: bool | None = None
    ) -> float:
        return BiddingRoundFinancingService.get_coverage_percent(
            bidding_round,
            position,
            cache=cache,
            include_auto_renewed=include_auto_renewed,
        )

    @classmethod
    def get_bidder_average_factor(
        cls, bidding_round, position=None, *, cache: dict
    ) -> Decimal:
        return BiddingRoundFinancingService.get_bidder_average_factor(
            bidding_round, position, cache=cache
        )

    @classmethod
    def get_bidder_count(cls, bidding_round: BiddingRound) -> int:
        return BiddingRoundFinancingService.get_bidder_count(bidding_round)

    @classmethod
    def get_bidder_average_per_month(
        cls, bidding_round, position=None, *, cache: dict
    ) -> Decimal:
        return BiddingRoundFinancingService.get_bidder_average_per_month(
            bidding_round, position, cache=cache
        )

    @staticmethod
    def get_midpoint_amount(bid: Bid) -> Decimal:
        return BiddingRoundBidAmountService.get_midpoint_amount(bid)

    @classmethod
    def get_public_bidder_average_factor(cls, bidding_round, cache: dict) -> Decimal:
        return BiddingRoundFinancingService.get_public_bidder_average_factor(
            bidding_round, cache
        )

    @classmethod
    def get_public_bid_reached_per_year(cls, bidding_round, cache: dict) -> Decimal:
        return BiddingRoundFinancingService.get_public_bid_reached_per_year(
            bidding_round, cache
        )

    @classmethod
    def get_bid_monthly_amount(cls, bid: Bid, position: Decimal) -> Decimal:
        return BiddingRoundBidAmountService.get_bid_monthly_amount(bid, position)

    @classmethod
    def get_item_monthly_amount(
        cls,
        bid: Bid,
        position: Decimal | float | None = None,
        bidding_round: BiddingRound | None = None,
    ) -> Decimal:
        return BiddingRoundBidAmountService.get_item_monthly_amount(
            bid, position, bidding_round
        )

    @classmethod
    def get_recommended_level(
        cls,
        bidding_round: BiddingRound,
        cache: dict,
        include_auto_renewed: bool | None = None,
    ) -> int:
        return BiddingRoundFinancingService.get_recommended_level(
            bidding_round, cache, include_auto_renewed
        )

    @classmethod
    def get_coverage_status(
        cls,
        bidding_round,
        position=None,
        *,
        cache: dict,
        include_auto_renewed: bool | None = None
    ) -> str:
        return BiddingRoundFinancingService.get_coverage_status(
            bidding_round,
            position,
            cache=cache,
            include_auto_renewed=include_auto_renewed,
        )

    @classmethod
    def build_levels_evaluation(
        cls,
        bidding_round: BiddingRound,
        cache: dict,
        include_auto_renewed: bool | None = None,
    ) -> dict:
        return BiddingRoundFinancingService.build_levels_evaluation(
            bidding_round, cache, include_auto_renewed
        )

    @classmethod
    def get_capacity_shares(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        return BiddingRoundFinancingService.get_capacity_shares(bidding_round, cache)

    @classmethod
    def get_capacity_exceeded_errors(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> list[str]:
        return BiddingRoundFinancingService.get_capacity_exceeded_errors(
            bidding_round, cache
        )

    @classmethod
    def get_current_shares(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        return BiddingRoundFinancingService.get_current_shares(bidding_round, cache)

    @classmethod
    def get_auto_renewed_shares(cls, bidding_round, cache) -> Decimal:
        return BiddingRoundAutoRenewedService.get_auto_renewed_shares(
            bidding_round, cache
        )

    @classmethod
    def get_utilization_percent(cls, capacity: Decimal, current: Decimal) -> float:
        return BiddingRoundFinancingService.get_utilization_percent(capacity, current)

    @classmethod
    def build_stats(
        cls, bidding_round, cache, include_auto_renewed=None, bid_range_position=50
    ) -> list:
        return BiddingRoundFinancingService.build_stats(
            bidding_round, cache, include_auto_renewed, bid_range_position
        )

    @classmethod
    def build_totals(cls, stats, extra_reached_per_year=Decimal("0")) -> dict:
        return BiddingRoundFinancingService.build_totals(stats, extra_reached_per_year)

    @classmethod
    def build_financing_projection(
        cls, bidding_round: BiddingRound, cache: dict, include_auto_renewed: bool = True
    ) -> dict:
        return BiddingRoundFinancingService.build_financing_projection(
            bidding_round, cache, include_auto_renewed
        )

    @classmethod
    def build_current_financing(
        cls,
        bidding_round,
        cache,
        position=None,
        include_auto_renewed=None,
        projection=None,
        bid_reached_override=None,
    ) -> dict:
        return BiddingRoundFinancingService.build_current_financing(
            bidding_round,
            cache,
            position,
            include_auto_renewed,
            projection,
            bid_reached_override,
        )

    @classmethod
    def get_public_evaluation_position(cls, bidding_round, cache) -> Decimal:
        return BiddingRoundFinancingService.get_public_evaluation_position(
            bidding_round, cache
        )

    @classmethod
    def build_average_bid(cls, bidding_round: BiddingRound, cache: dict) -> dict:
        return BiddingRoundFinancingService.build_average_bid(bidding_round, cache)

    @classmethod
    def build_results_table(
        cls,
        bidding_round,
        cache,
        bids_by_member_id=None,
        serialized_bids_by_member_id=None,
        filter_="all",
        sort="name",
    ) -> dict:
        return BiddingRoundEvaluationService.build_results_table(
            bidding_round,
            cache,
            bids_by_member_id,
            serialized_bids_by_member_id,
            filter_,
            sort,
        )

    @classmethod
    def build_public_pickup_location_utilization(cls, bidding_round, cache) -> dict:
        return BiddingRoundEvaluationService.build_public_pickup_location_utilization(
            bidding_round, cache
        )

    @classmethod
    def build_public_evaluation(cls, bidding_round, cache) -> dict:
        return BiddingRoundEvaluationService.build_public_evaluation(
            bidding_round, cache
        )

    @classmethod
    def build_admin_evaluation(
        cls,
        bidding_round,
        cache,
        position=None,
        include_auto_renewed=None,
        bid_range_position=None,
        filter_="all",
        sort="name",
    ) -> dict:
        return BiddingRoundEvaluationService.build_admin_evaluation(
            bidding_round,
            cache,
            position,
            include_auto_renewed,
            bid_range_position,
            filter_,
            sort,
        )
