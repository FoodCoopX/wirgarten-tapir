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


class BiddingRoundBidAmountService:
    @classmethod
    def get_level_position(cls, level: int, bidding_round: BiddingRound) -> Decimal:
        """Position of a bid level on the 0/100 axis.

        The bid range has two levels (green at 0, red at 100); the simple
        procedure keeps the 0/50/100 axis for one to three levels.
        """
        if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            return Decimal("0") if level == 1 else Decimal("100")
        return Decimal(str((level - 1) * 50))

    @classmethod
    def clamp_position(cls, position: Decimal) -> Decimal:
        return min(max(position, BID_RANGE_POSITION_MIN), BID_RANGE_POSITION_MAX)

    @classmethod
    def get_amount_for_position(cls, bid: Bid, position: Decimal) -> Decimal:
        """Amount per share at a position on the 0/100 axis.

        The bid range interpolates linearly between green (0) and red (100).
        A simple round has one amount per level, so the position snaps to the
        nearest level instead of interpolating.
        """
        position = cls.clamp_position(position)
        if bid.round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            return bid.amount_1 + (bid.amount_2 - bid.amount_1) * position / Decimal(
                "100"
            )
        level = round(position / Decimal("50")) + 1
        level = min(max(level, 1), bid.round.bid_levels or 1)
        return getattr(bid, f"amount_{level}")

    @classmethod
    def get_surcharge_factor(cls, bidding_round: BiddingRound) -> Decimal:
        if bidding_round.average_bid_locked_at is None:
            return Decimal("1")
        return Decimal("1") + Decimal(bidding_round.locked_surcharge_percent) / 100

    @classmethod
    def _apply_surcharge_and_cap(
        cls, amount, bid: Bid, bidding_round, factor, surcharge_on_bids
    ) -> Decimal:
        if not surcharge_on_bids:
            return amount
        amount = amount * factor
        if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            red = bid.amount_2 or bid.amount_1 or Decimal("0")
            amount = min(amount, red)
        return amount

    @classmethod
    def get_effective_amount(cls, bid: Bid, position: Decimal) -> Decimal:
        amount = cls.get_amount_for_position(bid, position)
        bidding_round = bid.round
        return cls._apply_surcharge_and_cap(
            amount,
            bid,
            bidding_round,
            cls.get_surcharge_factor(bidding_round),
            bool(
                bidding_round.average_bid_locked_at is not None
                and bidding_round.locked_surcharge_on_bids
            ),
        )

    @staticmethod
    def get_counting_amount(bid: Bid) -> Decimal:
        """The amount that counts for totals: the mid position of the range."""
        if bid.round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            return (bid.amount_1 + bid.amount_2) / Decimal("2")
        return bid.amount_2 if bid.amount_2 is not None else bid.amount_1

    @classmethod
    def get_product_size(
        cls, product: Product, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        cache_key = ("bidding_round_product_sizes", bidding_round.id)
        if cache_key not in cache:
            cache[cache_key] = {
                price.product_id: price.size
                for price in BiddingRoundProductPrice.objects.filter(
                    round=bidding_round
                )
            }
        size = cache[cache_key].get(product.id)
        if size is not None:
            return Decimal(size)
        return ProductSizeService.get_size(
            product, bidding_round.growing_period, cache=cache
        )

    @staticmethod
    def get_midpoint_amount(bid: Bid) -> Decimal:
        amounts = [
            amount
            for amount in (bid.amount_1, bid.amount_2, bid.amount_3)
            if amount is not None
        ]
        if not amounts:
            return Decimal("0")
        return (min(amounts) + max(amounts)) / Decimal("2")

    @classmethod
    def get_bid_monthly_amount(cls, bid: Bid, position: Decimal) -> Decimal:
        return cls.get_effective_amount(bid, position) * bid.quantity

    @classmethod
    def get_item_monthly_amount(
        cls,
        bid: Bid,
        position: Decimal | float | None = None,
        bidding_round: BiddingRound | None = None,
    ) -> Decimal:
        return cls.get_bid_monthly_amount(bid, position)

    @classmethod
    def _interpolate(
        cls, green: Decimal, yellow: Decimal, red: Decimal, position: Decimal
    ) -> Decimal:
        if position <= 50:
            return green + (yellow - green) * (position / Decimal("50"))
        return yellow + (red - yellow) * ((position - Decimal("50")) / Decimal("50"))

    @classmethod
    def _get_amount_for_position(cls, bid: Bid, position: Decimal) -> Decimal:
        return cls.get_amount_for_position(bid, position)
