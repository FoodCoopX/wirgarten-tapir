from decimal import Decimal

from django.db.models import QuerySet

from tapir.associations.models import AssociationMembershipType
from tapir.associations.services.association_membership_price_type_getter import (
    AssociationMembershipTypePriceGetter,
)
from tapir.bidding_round.config import BIDDING_ROUND_PROCEDURE_BID_RANGE
from tapir.bidding_round.models import BiddingRound
from tapir.bidding_round.services.bidding_round_auto_renewed_service import (
    BiddingRoundAutoRenewedService,
)
from tapir.bidding_round.services.bidding_round_bid_amount_service import (
    BiddingRoundBidAmountService,
)
from tapir.bidding_round.services.bidding_round_delivery_charge_service import (
    BiddingRoundDeliveryChargeService,
)
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import ProductType
from tapir.wirgarten.utils import legal_status_is_association

COVERAGE_STATUS_GREEN_PERCENT = 100.0
COVERAGE_STATUS_YELLOW_PERCENT = 90.0
RECOMMENDED_COVERAGE_PERCENT = 90.0
LEVEL_KEYS = {1: "green", 2: "yellow", 3: "red"}
BID_RANGE_LEVEL_KEYS = {1: "green", 2: "red"}


class BiddingRoundFinancingService:
    @classmethod
    def get_target_per_year(cls, bidding_round: BiddingRound) -> Decimal:
        return bidding_round.target_amount_per_year or Decimal("0")

    @classmethod
    def get_default_position(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        if (
            bidding_round.average_bid_locked_at is not None
            and bidding_round.locked_bid_range_position is not None
        ):
            return BiddingRoundBidAmountService.clamp_position(
                bidding_round.locked_bid_range_position
            )
        if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            return Decimal("50")
        return BiddingRoundBidAmountService.get_level_position(
            cls.get_recommended_level(bidding_round, cache), bidding_round
        )

    @classmethod
    def build_locked_average_bid(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None,
        surcharge_percent: Decimal | None,
        surcharge_on_bids: bool,
        surcharge_on_average: bool,
        cache: dict,
    ) -> dict:
        factor = (
            Decimal("1") + Decimal(str(surcharge_percent or 0)) / 100
            if surcharge_on_bids
            else Decimal("1")
        )
        total_amount = Decimal("0")
        total_shares = Decimal("0")
        for bid in cls._bids(bidding_round, cache):
            amount = BiddingRoundBidAmountService.get_amount_for_position(bid, position)
            total_amount += (
                BiddingRoundBidAmountService._apply_surcharge_and_cap(
                    amount,
                    bid,
                    bidding_round,
                    factor,
                    bool(surcharge_on_bids),
                )
                * bid.quantity
            )
            total_shares += (
                BiddingRoundBidAmountService.get_product_size(
                    bid.product, bidding_round, cache
                )
                * bid.quantity
            )
        if total_shares == 0:
            per_share_month = Decimal("0")
        else:
            per_share_month = total_amount / total_shares
        if surcharge_on_average:
            per_share_month = per_share_month * (
                Decimal("1") + Decimal(str(surcharge_percent or 0)) / 100
            )
        return {
            "bidder_amount_per_share_per_month": per_share_month.quantize(
                Decimal("0.01")
            ),
            "bidder_amount_per_share_per_year": (per_share_month * 12).quantize(
                Decimal("0.01")
            ),
        }

    @classmethod
    def get_reached_per_year(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None = None,
        *,
        cache: dict,
    ) -> Decimal:
        if position is None:
            position = cls.get_default_position(bidding_round, cache)
        total = sum(
            (
                BiddingRoundBidAmountService.get_bid_monthly_amount(bid, position) * 12
                for bid in cls._bids(bidding_round, cache)
            ),
            Decimal("0"),
        )
        if bidding_round.include_auto_renewed:
            total += BiddingRoundAutoRenewedService.get_auto_renewed_per_year(
                bidding_round, cache
            )
        return total

    @classmethod
    def build_financing_projection(
        cls, bidding_round, cache, include_auto_renewed=True
    ) -> dict:
        target_per_year = cls.get_target_per_year(bidding_round)
        capacity_shares = cls.get_capacity_shares(bidding_round, cache)
        bid_shares = cls.get_current_shares(bidding_round, cache)

        auto_renewed = (
            BiddingRoundAutoRenewedService.get_auto_renewed_by_member(
                bidding_round, cache
            )
            if include_auto_renewed
            else {}
        )
        auto_euro = sum(
            (entry["yearly_reference"] for entry in auto_renewed.values()),
            Decimal("0"),
        )
        auto_shares = (
            BiddingRoundAutoRenewedService._get_auto_renewed_shares(
                bidding_round, cache
            )
            if include_auto_renewed
            else Decimal("0")
        )

        extra_positions = cls.build_extra_positions(bidding_round, cache=cache)
        membership_per_year = (
            extra_positions["membership"]["reached_per_year"]
            if extra_positions["membership"]["applicable"]
            else Decimal("0")
        )
        delivery_charge_per_year = (
            extra_positions["delivery_charge"]["reached_per_year"]
            if extra_positions["delivery_charge"]["applicable"]
            else Decimal("0")
        )
        fixed_per_year = auto_euro + membership_per_year + delivery_charge_per_year

        def build_level(position):
            reached_per_year = cls.get_reached_per_year(
                bidding_round, position, cache=cache
            )
            average_per_share_per_month = (
                reached_per_year / (bid_shares * 12) if bid_shares else Decimal("0")
            )
            return {
                "reached_per_year": reached_per_year,
                "average_per_share_per_month": average_per_share_per_month.quantize(
                    Decimal("0.01")
                ),
            }

        return {
            "target_per_year": target_per_year,
            "capacity_shares": capacity_shares,
            "bid_shares": bid_shares,
            "auto_shares": auto_shares,
            "remaining_shares": max(
                capacity_shares - bid_shares - auto_shares, Decimal("0")
            ),
            "fixed_per_year": fixed_per_year,
            "auto_renew_per_year": auto_euro,
            "membership_per_year": membership_per_year,
            "delivery_charge_per_year": delivery_charge_per_year,
            "membership_included_in_product_type": False,
            "levels": {
                "green": build_level(Decimal("0")),
                "yellow": build_level(Decimal("50")),
                "red": build_level(Decimal("100")),
            },
        }

    @classmethod
    def build_non_bidder_rate_per_share(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        if (
            bidding_round.average_bid_locked_at is not None
            and bidding_round.locked_bidder_average_per_share_per_month is not None
        ):
            return bidding_round.locked_bidder_average_per_share_per_month
        position = cls.get_default_position(bidding_round, cache)
        total_amount = Decimal("0")
        total_shares = Decimal("0")
        for bid in cls._bids(bidding_round, cache):
            total_amount += BiddingRoundBidAmountService.get_effective_amount(
                bid, position
            )
            total_shares += BiddingRoundBidAmountService.get_product_size(
                bid.product, bidding_round, cache
            )
        if total_shares == 0:
            return Decimal("0")
        rate = total_amount / total_shares
        if (
            bidding_round.average_bid_locked_at is not None
            and bidding_round.locked_surcharge_on_average
        ):
            rate = rate * (
                Decimal("1") + Decimal(bidding_round.locked_surcharge_percent) / 100
            )
        return rate.quantize(Decimal("0.01"))

    @classmethod
    def build_extra_positions(cls, bidding_round: BiddingRound, cache: dict) -> dict:
        product_type = bidding_round.product_type
        return {
            "membership": cls._get_membership_position(bidding_round, cache),
            "delivery_charge": cls._get_delivery_charge_position(
                bidding_round, product_type, cache
            ),
        }

    @classmethod
    def _get_membership_position(cls, bidding_round: BiddingRound, cache: dict) -> dict:
        position = {
            "label": "Mitgliedschaft",
            "reached_per_year": Decimal("0"),
            "applicable": False,
        }
        if not legal_status_is_association(cache):
            return position

        membership_type = (
            AssociationMembershipType.objects.filter(
                deleted=False, hidden_in_bestell_wizard=False
            )
            .order_by("order_in_bestell_wizard")
            .first()
        )
        if membership_type is None:
            return position
        price = AssociationMembershipTypePriceGetter.get_price(
            membership_type=membership_type,
            reference_date=bidding_round.growing_period.start_date,
            cache=cache,
        )
        if not price:
            return position
        position["reached_per_year"] = price * 12 * bidding_round.bids.count()
        position["applicable"] = True
        return position

    @classmethod
    def _get_delivery_charge_position(
        cls, bidding_round: BiddingRound, product_type: ProductType, cache: dict
    ) -> dict:
        position = {
            "label": "Lieferzuschlag",
            "reached_per_year": Decimal("0"),
            "applicable": False,
        }
        if product_type is None:
            return position

        reference_date = bidding_round.growing_period.start_date
        bids_per_pickup_location = {}
        for bid in bidding_round.bids.all():
            pickup_location_id = (
                MemberPickupLocationGetter.get_member_pickup_location_id_from_cache(
                    member_id=bid.member_id,
                    reference_date=reference_date,
                    cache=cache,
                )
            )
            if pickup_location_id is None:
                continue
            bids_per_pickup_location[pickup_location_id] = (
                bids_per_pickup_location.get(pickup_location_id, 0) + 1
            )

        charge_by_location = {
            pickup_location_id: BiddingRoundDeliveryChargeService.get_yearly_delivery_charge(
                pickup_location_id=pickup_location_id,
                product_type=product_type,
                growing_period=bidding_round.growing_period,
                cache=cache,
            )
            for pickup_location_id in bids_per_pickup_location
        }
        position["reached_per_year"] = sum(
            (
                charge_by_location.get(pickup_location_id, Decimal("0")) * count
                for pickup_location_id, count in bids_per_pickup_location.items()
            ),
            Decimal("0"),
        )
        position["applicable"] = position["reached_per_year"] > 0
        return position

    @classmethod
    def get_coverage_percent(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None = None,
        *,
        cache: dict,
    ) -> float:
        target = cls.get_target_per_year(bidding_round)
        if target == 0:
            return 0.0
        return float(
            cls.get_reached_per_year(bidding_round, position, cache=cache)
            / target
            * 100
        )

    @classmethod
    def get_bidder_average_per_share_per_month(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None = None,
        *,
        cache: dict,
    ) -> Decimal:
        if (
            bidding_round.average_bid_locked_at is not None
            and bidding_round.locked_bidder_average_per_share_per_month is not None
        ):
            return bidding_round.locked_bidder_average_per_share_per_month
        if position is None:
            position = cls.get_default_position(bidding_round, cache)
        total_amount = Decimal("0")
        total_shares = Decimal("0")
        for bid in cls._bids(bidding_round, cache):
            total_amount += BiddingRoundBidAmountService.get_bid_monthly_amount(
                bid, position
            )
            total_shares += (
                BiddingRoundBidAmountService.get_product_size(
                    bid.product, bidding_round, cache
                )
                * bid.quantity
            )
        if total_shares == 0:
            return Decimal("0")
        return total_amount / total_shares

    @classmethod
    def get_bidder_average_per_month(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None = None,
        *,
        cache: dict,
    ) -> Decimal:
        if position is None:
            position = cls.get_default_position(bidding_round, cache)
        amounts = [
            BiddingRoundBidAmountService.get_bid_monthly_amount(bid, position)
            for bid in cls._bids(bidding_round, cache)
        ]
        if not amounts:
            return Decimal("0")
        return sum(amounts, Decimal("0")) / len(amounts)

    @classmethod
    def get_recommended_level(cls, bidding_round: BiddingRound, cache: dict) -> int:
        if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            return 2
        levels = max(1, min(3, bidding_round.bid_levels))
        for level in range(1, levels + 1):
            if (
                cls.get_coverage_percent(
                    bidding_round,
                    BiddingRoundBidAmountService.get_level_position(
                        level, bidding_round
                    ),
                    cache=cache,
                )
                >= RECOMMENDED_COVERAGE_PERCENT
            ):
                return level
        return levels

    @classmethod
    def get_coverage_status(
        cls,
        bidding_round: BiddingRound,
        position: Decimal | None = None,
        *,
        cache: dict,
    ) -> str:
        coverage = cls.get_coverage_percent(bidding_round, position, cache=cache)
        if coverage >= COVERAGE_STATUS_GREEN_PERCENT:
            return "green"
        if coverage >= COVERAGE_STATUS_YELLOW_PERCENT:
            return "yellow"
        return "red"

    @classmethod
    def build_levels_evaluation(cls, bidding_round: BiddingRound, cache: dict) -> dict:
        if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            level_keys = BID_RANGE_LEVEL_KEYS
        else:
            level_keys = LEVEL_KEYS
        return {
            level_key: {
                "reached_per_year": str(
                    cls.get_reached_per_year(
                        bidding_round,
                        BiddingRoundBidAmountService.get_level_position(
                            level, bidding_round
                        ),
                        cache=cache,
                    )
                ),
                "coverage_percent": cls.get_coverage_percent(
                    bidding_round,
                    BiddingRoundBidAmountService.get_level_position(
                        level, bidding_round
                    ),
                    cache=cache,
                ),
                "coverage_status": cls.get_coverage_status(
                    bidding_round,
                    BiddingRoundBidAmountService.get_level_position(
                        level, bidding_round
                    ),
                    cache=cache,
                ),
                "bidder_average_per_month": str(
                    cls.get_bidder_average_per_month(
                        bidding_round,
                        BiddingRoundBidAmountService.get_level_position(
                            level, bidding_round
                        ),
                        cache=cache,
                    )
                ),
            }
            for level, level_key in level_keys.items()
        }

    @classmethod
    def get_capacity_shares(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        capacity = TapirCache.get_product_type_capacity_at_date(
            cache=cache,
            product_type=bidding_round.product_type,
            reference_date=bidding_round.growing_period.start_date,
        )
        if capacity is None or capacity.capacity is None:
            return Decimal("0")
        return Decimal(capacity.capacity).quantize(Decimal("0.01"))

    @classmethod
    def get_current_shares(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        total = Decimal("0")
        for bid in cls._bids(bidding_round, cache):
            total += (
                BiddingRoundBidAmountService.get_product_size(
                    bid.product, bidding_round, cache
                )
                * bid.quantity
            )
        return total

    @classmethod
    def get_utilization_percent(cls, capacity: Decimal, current: Decimal) -> float:
        if capacity == 0:
            return 0.0
        return float(current / capacity * 100)

    @classmethod
    def build_public_evaluation(cls, bidding_round: BiddingRound, cache: dict) -> dict:
        position = cls.get_default_position(bidding_round, cache)
        capacity_shares = cls.get_capacity_shares(bidding_round, cache)
        current_shares = cls.get_current_shares(
            bidding_round, cache
        ) + BiddingRoundAutoRenewedService.get_auto_renewed_shares(bidding_round, cache)
        return {
            "bidding_procedure": bidding_round.bidding_procedure,
            "bid_levels": bidding_round.bid_levels,
            "recommended_level": cls.get_recommended_level(bidding_round, cache),
            "bid_range_position": float(position),
            "coverage_status": cls.get_coverage_status(
                bidding_round, position, cache=cache
            ),
            "target_per_year": str(cls.get_target_per_year(bidding_round)),
            "capacity_shares": str(capacity_shares),
            "current_shares": str(current_shares),
            "utilization_percent": cls.get_utilization_percent(
                capacity_shares, current_shares
            ),
            "coverage_percent": cls.get_coverage_percent(
                bidding_round, position, cache=cache
            ),
            "bidder_average_per_month": str(
                cls.get_bidder_average_per_month(bidding_round, position, cache=cache)
            ),
            "bidder_average_per_share_per_month": str(
                cls.get_bidder_average_per_share_per_month(
                    bidding_round, position, cache=cache
                ).quantize(Decimal("0.01"))
            ),
            "levels": cls.build_levels_evaluation(bidding_round, cache),
        }

    @classmethod
    def _bids(cls, bidding_round: BiddingRound, cache: dict) -> QuerySet:
        key = ("bidding_round_bids", bidding_round.id)
        if key not in cache:
            cache[key] = list(bidding_round.bids.select_related("product", "round"))
        return cache[key]
