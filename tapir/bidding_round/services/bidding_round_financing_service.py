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


class BiddingRoundFinancingService:
    @classmethod
    def get_target_per_year(cls, bidding_round: BiddingRound) -> Decimal:
        return bidding_round.target_amount_per_year or Decimal("0")

    @classmethod
    def get_default_position(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        if bidding_round.average_bid_locked_at is not None:
            if bidding_round.locked_bid_range_position is not None:
                return BiddingRoundBidAmountService.clamp_position(
                    bidding_round.locked_bid_range_position
                )
            return Decimal("50")
        if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            return Decimal("50")
        return BiddingRoundBidAmountService.get_level_position(
            cls.get_recommended_level(bidding_round, cache), bidding_round
        )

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
        if not cls.has_bids(bidding_round, cache):
            reference = cls.get_reference_average_per_share(bidding_round, cache)
            return {
                "bidder_amount_per_share_per_month": reference,
                "bidder_amount_per_share_per_year": (reference * 12).quantize(
                    Decimal("0.01")
                ),
            }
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
        bidding_round,
        position=None,
        *,
        cache: dict,
        include_auto_renewed: bool | None = None,
    ) -> Decimal:
        if position is None:
            position = cls.get_default_position(bidding_round, cache)
        total = cls._get_reached_per_year(bidding_round, position, cache)
        if include_auto_renewed is None:
            include_auto_renewed = bidding_round.include_auto_renewed
        if include_auto_renewed:
            total += BiddingRoundAutoRenewedService.get_auto_renewed_per_year(
                bidding_round, cache
            )
        return total

    @classmethod
    def _get_reached_per_year(
        cls, bidding_round: BiddingRound, position: Decimal | float | None, cache: dict
    ) -> Decimal:
        """Bid-only reached amount of the round at a position, without auto-renewal."""
        return sum(
            (
                BiddingRoundBidAmountService.get_bid_monthly_amount(bid, position) * 12
                for bid in cls._bids(bidding_round, cache)
            ),
            Decimal("0"),
        )

    @classmethod
    def has_bids(cls, bidding_round: BiddingRound, cache: dict) -> bool:
        return bool(cls._bids(bidding_round, cache))

    @classmethod
    def get_reference_average_per_share(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        prices = list(bidding_round.prices.select_related("product").all())
        price = next((entry for entry in prices if entry.product.base), None)
        if price is None and prices:
            price = sorted(prices, key=lambda entry: entry.product.name)[0]
        if price is None:
            return Decimal("0")
        return BiddingRoundAutoRenewedService.get_reference_value(
            bidding_round, price.product, cache
        ).quantize(Decimal("0.01"))

    @classmethod
    def build_non_bidder_rate_per_share(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        if (
            bidding_round.average_bid_locked_at is not None
            and bidding_round.locked_bidder_average_per_share_per_month is not None
        ):
            return bidding_round.locked_bidder_average_per_share_per_month
        if not cls.has_bids(bidding_round, cache):
            return cls.get_reference_average_per_share(bidding_round, cache)
        position = cls.get_default_position(bidding_round, cache)
        total_amount = Decimal("0")
        total_shares = Decimal("0")
        for bid in cls._bids(bidding_round, cache):
            total_amount += (
                BiddingRoundBidAmountService.get_effective_amount(bid, position)
                * bid.quantity
            )
            total_shares += (
                BiddingRoundBidAmountService.get_product_size(
                    bid.product, bidding_round, cache
                )
                * bid.quantity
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
    def build_extra_positions(cls, bidding_round, cache) -> dict:
        cache_key = ("bidding_round_extra_positions", bidding_round.id)
        if cache_key in cache:
            return cache[cache_key]
        positions = {
            "membership": cls._get_membership_position(bidding_round, cache),
            "delivery_charge": cls._get_delivery_charge_position(
                bidding_round, bidding_round.product_type, cache
            ),
        }
        cache[cache_key] = positions
        return positions

    @classmethod
    def _get_membership_position(cls, bidding_round, cache) -> dict:
        position = {
            "label": "Mitgliedschaft",
            "reached_per_year": Decimal("0"),
            "applicable": False,
        }
        is_association = legal_status_is_association(cache)
        if not is_association:
            return position

        membership_fee_waived = get_parameter_value(
            key=ParameterKeys.ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS,
            cache=cache,
        )
        if membership_fee_waived:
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
    def _get_delivery_charge_position(cls, bidding_round, product_type, cache) -> dict:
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
        bidding_round,
        position=None,
        *,
        cache: dict,
        include_auto_renewed: bool | None = None,
    ) -> float:
        target = cls.get_target_per_year(bidding_round)
        if target == 0:
            return 0.0
        return float(
            cls.get_reached_per_year(
                bidding_round,
                position,
                include_auto_renewed=include_auto_renewed,
                cache=cache,
            )
            / target
            * 100
        )

    @classmethod
    def get_bidder_average_per_share_per_month(
        cls, bidding_round, position=None, *, cache: dict
    ) -> Decimal:
        if (
            bidding_round.average_bid_locked_at is not None
            and bidding_round.locked_bidder_average_per_share_per_month is not None
        ):
            return bidding_round.locked_bidder_average_per_share_per_month
        if not cls.has_bids(bidding_round, cache):
            return cls.get_reference_average_per_share(bidding_round, cache)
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
            return cls.get_reference_average_per_share(bidding_round, cache)
        return total_amount / total_shares

    @classmethod
    def get_bidder_count(cls, bidding_round: BiddingRound) -> int:
        return bidding_round.bids.count()

    @classmethod
    def get_bidder_average_per_month(
        cls, bidding_round, position=None, *, cache: dict
    ) -> Decimal:
        if position is None:
            position = cls.get_default_position(bidding_round, cache)
        amounts = [
            BiddingRoundBidAmountService.get_bid_monthly_amount(bid, position)
            for bid in cls._bids(bidding_round, cache)
        ]
        if not amounts:
            return cls.get_reference_average_per_share(bidding_round, cache)
        return sum(amounts, Decimal("0")) / len(amounts)

    @classmethod
    def get_public_bidder_average_per_share_per_month(
        cls, bidding_round, cache: dict
    ) -> Decimal:
        if (
            bidding_round.average_bid_locked_at is not None
            and bidding_round.locked_bidder_average_per_share_per_month is not None
        ):
            return bidding_round.locked_bidder_average_per_share_per_month
        bids = cls._bids(bidding_round, cache)
        if not bids:
            return cls.get_reference_average_per_share(bidding_round, cache)
        total_amount = Decimal("0")
        total_size = Decimal("0")
        for bid in bids:
            total_amount += (
                BiddingRoundBidAmountService.get_midpoint_amount(bid) * bid.quantity
            )
            total_size += (
                BiddingRoundBidAmountService.get_product_size(
                    bid.product, bidding_round, cache
                )
                * bid.quantity
            )
        if total_size == 0:
            return cls.get_reference_average_per_share(bidding_round, cache)
        return (total_amount / total_size).quantize(Decimal("0.01"))

    @classmethod
    def get_public_bid_reached_per_year(cls, bidding_round, cache: dict) -> Decimal:
        total = Decimal("0")
        for bid in cls._bids(bidding_round, cache):
            total += (
                BiddingRoundBidAmountService.get_midpoint_amount(bid)
                * bid.quantity
                * 12
            )
        return total

    @classmethod
    def get_recommended_level(
        cls,
        bidding_round: BiddingRound,
        cache: dict,
        include_auto_renewed: bool | None = None,
    ) -> int:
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
                    include_auto_renewed=include_auto_renewed,
                    cache=cache,
                )
                >= RECOMMENDED_COVERAGE_PERCENT
            ):
                return level
        return levels

    @classmethod
    def get_coverage_status(
        cls,
        bidding_round,
        position=None,
        *,
        cache: dict,
        include_auto_renewed: bool | None = None,
    ) -> str:
        coverage = cls.get_coverage_percent(
            bidding_round,
            position,
            include_auto_renewed=include_auto_renewed,
            cache=cache,
        )
        if coverage >= COVERAGE_STATUS_GREEN_PERCENT:
            return "green"
        if coverage >= COVERAGE_STATUS_YELLOW_PERCENT:
            return "yellow"
        return "red"

    @classmethod
    def build_levels_evaluation(
        cls,
        bidding_round: BiddingRound,
        cache: dict,
        include_auto_renewed: bool | None = None,
    ) -> dict:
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
                        include_auto_renewed=include_auto_renewed,
                        cache=cache,
                    )
                ),
                "coverage_percent": cls.get_coverage_percent(
                    bidding_round,
                    BiddingRoundBidAmountService.get_level_position(
                        level, bidding_round
                    ),
                    include_auto_renewed=include_auto_renewed,
                    cache=cache,
                ),
                "coverage_status": cls.get_coverage_status(
                    bidding_round,
                    BiddingRoundBidAmountService.get_level_position(
                        level, bidding_round
                    ),
                    include_auto_renewed=include_auto_renewed,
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
    def get_capacity_exceeded_errors(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> list[str]:
        """Reasons why the bids and auto-renewals do not fit the share or pickup
        location capacities. An empty list means everything fits."""
        errors = []
        projection = cls.build_financing_projection(
            bidding_round,
            cache,
            include_auto_renewed=bidding_round.include_auto_renewed,
        )
        capacity_shares = projection["capacity_shares"]
        required_shares = projection["bid_shares"] + projection["auto_shares"]
        if capacity_shares > 0 and required_shares > capacity_shares:
            errors.append(
                _(
                    "Die Gebote und Auto-Verlängerungen benötigen %(required)s Anteile, verfügbar sind %(capacity)s."
                )
                % {"required": required_shares, "capacity": capacity_shares}
            )
        from tapir.bidding_round.services.bidding_round_evaluation_service import (
            BiddingRoundEvaluationService,
        )

        for entry in BiddingRoundEvaluationService._build_pickup_location_capacity(
            bidding_round, cache=cache
        ):
            if entry["capacity"] > 0 and entry["demand"] > entry["capacity"]:
                errors.append(
                    _(
                        "Der Abholort %(name)s ist überlastet: %(demand)s von %(capacity)s Anteilen."
                    )
                    % {
                        "name": entry["pickup_location"].name,
                        "demand": entry["demand"],
                        "capacity": entry["capacity"],
                    }
                )
        return errors

    @classmethod
    def _get_target_shares(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        return cls.get_capacity_shares(bidding_round, cache)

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
    def _get_reached_shares(cls, bidding_round: BiddingRound, cache: dict) -> Decimal:
        return cls.get_current_shares(bidding_round, cache)

    @classmethod
    def get_utilization_percent(cls, capacity: Decimal, current: Decimal) -> float:
        if capacity == 0:
            return 0.0
        return float(current / capacity * 100)

    @classmethod
    def _get_percent(cls, part: Decimal, whole: Decimal) -> float:
        if not whole or whole <= 0:
            return None
        return float(part / whole * 100)

    @classmethod
    def _get_deficit(cls, target: Decimal, reached: Decimal) -> Decimal:
        if target is not None and reached < target:
            return target - reached
        return None

    @classmethod
    def _get_coverage_status(cls, percent: float) -> str:
        if percent is None:
            return None
        if percent >= 100:
            return "green"
        if percent >= 90:
            return "yellow"
        return "red"

    @classmethod
    def build_stats(
        cls,
        bidding_round,
        cache,
        include_auto_renewed=None,
        bid_range_position=50,
    ) -> list:
        bid_range_position = BiddingRoundBidAmountService.clamp_position(
            bid_range_position
        )
        if include_auto_renewed is None:
            include_auto_renewed = bidding_round.include_auto_renewed

        auto_renewed_contributions = {}
        if include_auto_renewed:
            auto_renewed_contributions = (
                BiddingRoundAutoRenewedService._get_auto_renewed_contributions(
                    bidding_round, cache=cache
                )
            )

        product_type_id = bidding_round.product_type_id
        target_per_year = cls.get_target_per_year(bidding_round)
        reached_per_year = cls._get_reached_per_year(
            bidding_round, bid_range_position, cache
        )
        target_shares = cls._get_target_shares(bidding_round, cache)
        reached_shares = cls._get_reached_shares(bidding_round, cache)

        auto_contribution = auto_renewed_contributions.get(
            product_type_id, {"euro": Decimal("0"), "shares": Decimal("0")}
        )
        reached_per_year += auto_contribution["euro"]
        reached_shares += auto_contribution["shares"]

        percent = cls._get_percent(reached_per_year, target_per_year)
        shares_percent = cls._get_percent(reached_shares, target_shares)

        return [
            {
                "product_type_id": product_type_id,
                "product_type_name": bidding_round.product_type.name,
                "target_per_year": target_per_year,
                "reached_per_year": reached_per_year,
                "percent": percent,
                "deficit": cls._get_deficit(target_per_year, reached_per_year),
                "coverage_status": cls._get_coverage_status(percent),
                "target_shares": target_shares,
                "reached_shares": reached_shares,
                "shares_percent": shares_percent,
                "shares_deficit": cls._get_deficit(target_shares, reached_shares),
                "shares_coverage_status": cls._get_coverage_status(shares_percent),
            }
        ]

    @classmethod
    def build_totals(cls, stats, extra_reached_per_year=Decimal("0")) -> dict:
        target_per_year = sum(
            (entry.get("target_per_year") or Decimal("0") for entry in stats),
            Decimal("0"),
        )
        reached_per_year = (
            sum(
                (entry.get("reached_per_year") or Decimal("0") for entry in stats),
                Decimal("0"),
            )
            + extra_reached_per_year
        )
        target_shares = sum(
            (entry.get("target_shares") or Decimal("0") for entry in stats),
            Decimal("0"),
        )
        reached_shares = sum(
            (entry.get("reached_shares") or Decimal("0") for entry in stats),
            Decimal("0"),
        )
        percent = cls._get_percent(reached_per_year, target_per_year)
        shares_percent = cls._get_percent(reached_shares, target_shares)
        return {
            "target_per_year": target_per_year,
            "reached_per_year": reached_per_year,
            "percent": percent,
            "deficit": cls._get_deficit(target_per_year, reached_per_year),
            "coverage_status": cls._get_coverage_status(percent),
            "target_shares": target_shares,
            "reached_shares": reached_shares,
            "shares_percent": shares_percent,
            "shares_deficit": cls._get_deficit(target_shares, reached_shares),
            "shares_coverage_status": cls._get_coverage_status(shares_percent),
        }

    @classmethod
    def build_financing_projection(
        cls,
        bidding_round: BiddingRound,
        cache: dict,
        include_auto_renewed: bool = True,
    ) -> dict:
        """Data for the solidarity slider: the existing bids' reached amount and the
        average per-share amount at the anchor levels (green/red for the bid range,
        green/yellow/red for simple rounds), plus the fixed contributions and the
        share counts. The frontend interpolates between the anchors to show the
        dynamic average bid and the coverage at full capacity.
        """
        target_per_year = cls.get_target_per_year(bidding_round)
        capacity_shares = cls.get_capacity_shares(bidding_round, cache)
        bid_shares = cls._get_reached_shares(bidding_round, cache)

        auto_renewed = (
            BiddingRoundAutoRenewedService._get_auto_renewed_contributions(
                bidding_round, cache=cache
            )
            if include_auto_renewed
            else {}
        )
        auto_shares = sum(
            (contribution["shares"] for contribution in auto_renewed.values()),
            Decimal("0"),
        )
        auto_euro = sum(
            (contribution["euro"] for contribution in auto_renewed.values()),
            Decimal("0"),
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
            reached_per_year = cls._get_reached_per_year(bidding_round, position, cache)
            average_per_share_per_month = (
                reached_per_year / (bid_shares * 12)
                if bid_shares
                else cls.get_reference_average_per_share(bidding_round, cache)
            )
            return {
                "reached_per_year": reached_per_year,
                "average_per_share_per_month": average_per_share_per_month.quantize(
                    Decimal("0.01")
                ),
            }

        green = build_level(Decimal("0"))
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
                "green": green,
                "yellow": build_level(Decimal("50")),
                "red": build_level(Decimal("100")),
            },
        }

    @classmethod
    def _interpolate_reached(cls, bidding_round, projection, position) -> Decimal:
        position = BiddingRoundBidAmountService.clamp_position(position)
        levels = projection["levels"]
        green = levels["green"]["reached_per_year"]
        red = levels["red"]["reached_per_year"]
        if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
            return green + (red - green) * position / Decimal("100")
        yellow = levels.get("yellow", {}).get("reached_per_year", green)
        if position <= 50:
            return green + (yellow - green) * position / Decimal("50")
        return yellow + (red - yellow) * ((position - Decimal("50")) / Decimal("50"))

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
        if include_auto_renewed is None:
            include_auto_renewed = bidding_round.include_auto_renewed
        if projection is None:
            projection = cls.build_financing_projection(
                bidding_round, cache, include_auto_renewed=include_auto_renewed
            )
        if position is None:
            position = cls.get_public_evaluation_position(bidding_round, cache)
        position = BiddingRoundBidAmountService.clamp_position(position)

        target = cls.get_target_per_year(bidding_round)
        if (
            bid_reached_override is not None
            and bidding_round.average_bid_locked_at is None
        ):
            base_bid_reached = bid_reached_override
            bid_reached = bid_reached_override
        else:
            base_bid_reached = cls._interpolate_reached(
                bidding_round, projection, position
            )
            if (
                bidding_round.average_bid_locked_at is not None
                and bidding_round.locked_surcharge_on_bids
            ):
                bid_reached = cls._get_reached_per_year(bidding_round, position, cache)
            else:
                bid_reached = base_bid_reached
        bid_shares = projection["bid_shares"]
        no_bids = not cls.has_bids(bidding_round, cache)
        reference_average = (
            cls.get_reference_average_per_share(bidding_round, cache)
            if no_bids
            else None
        )
        bidder_average = (
            reference_average
            if no_bids
            else (bid_reached / (bid_shares * 12) if bid_shares > 0 else Decimal("0"))
        )
        other_fixed = (
            projection["membership_per_year"] + projection["delivery_charge_per_year"]
        )
        auto_shares = projection["auto_shares"]
        remaining_shares = projection["remaining_shares"]
        payer_shares = (
            auto_shares + remaining_shares if include_auto_renewed else remaining_shares
        )
        base_average = (
            (target - other_fixed - base_bid_reached) / (payer_shares * 12)
            if payer_shares > 0
            else Decimal("0")
        )
        base_average = max(base_average, bidder_average)
        red_average = projection["levels"]["red"]["average_per_share_per_month"]
        average = base_average
        if (
            not no_bids
            and bidding_round.average_bid_locked_at is not None
            and bidding_round.locked_surcharge_on_average
        ):
            factor = BiddingRoundBidAmountService.get_surcharge_factor(bidding_round)
            if bidding_round.bidding_procedure == BIDDING_ROUND_PROCEDURE_BID_RANGE:
                average = min(base_average * factor, red_average)
            else:
                average = base_average * factor
        if no_bids:
            base_average = reference_average
            average = reference_average
        average = max(average, bidder_average)
        auto_total = (
            auto_shares * average * 12 if include_auto_renewed else Decimal("0")
        )
        current_total = bid_reached + other_fixed + auto_total
        coverage_percent = float(current_total / target * 100) if target > 0 else 0.0
        return {
            "position": position,
            "bid_reached": bid_reached,
            "bidder_average_per_month": bidder_average,
            "average_per_share_per_month": average,
            "current_total": current_total,
            "coverage_percent": coverage_percent,
        }

    @classmethod
    def get_public_evaluation_position(cls, bidding_round, cache) -> Decimal:
        if bidding_round.average_bid_locked_at is not None:
            return cls.get_default_position(bidding_round, cache)
        return Decimal("50")

    @classmethod
    def build_average_bid(cls, bidding_round: BiddingRound, cache: dict) -> dict:
        target_per_year = cls.get_target_per_year(bidding_round)
        capacity_shares = cls.get_capacity_shares(bidding_round, cache)

        if bidding_round.average_bid_locked_at is not None:
            amount_per_share_per_month = (
                bidding_round.locked_bidder_average_per_share_per_month
            )
            return {
                "target_per_year": target_per_year,
                "capacity_shares": capacity_shares,
                "amount_per_share_per_month": amount_per_share_per_month,
                "amount_per_share_per_year": (
                    (amount_per_share_per_month * 12).quantize(Decimal("0.01"))
                    if amount_per_share_per_month is not None
                    else None
                ),
            }

        # Share-weighted average of the submitted bids (per 1.0 share and month). If
        # there are no bids, the reference value per share is the fallback.
        bid_euro_per_year = Decimal("0")
        bid_shares = Decimal("0")
        effective_position = cls.get_default_position(bidding_round, cache=cache)
        for bid in cls._bids(bidding_round, cache):
            size = BiddingRoundBidAmountService.get_product_size(
                bid.product, bidding_round, cache
            )
            bid_euro_per_year += (
                BiddingRoundBidAmountService.get_amount_for_position(
                    bid, effective_position
                )
                * bid.quantity
                * 12
            )
            bid_shares += size * bid.quantity

        if bid_shares > 0:
            amount_per_share_per_year = bid_euro_per_year / bid_shares
        else:
            amount_per_share_per_year = (
                cls.get_reference_average_per_share(bidding_round, cache) * 12
            )

        if amount_per_share_per_year is None:
            return {
                "target_per_year": target_per_year,
                "capacity_shares": capacity_shares,
                "amount_per_share_per_month": None,
                "amount_per_share_per_year": None,
            }

        return {
            "target_per_year": target_per_year,
            "capacity_shares": capacity_shares,
            "amount_per_share_per_month": (amount_per_share_per_year / 12).quantize(
                Decimal("0.01")
            ),
            "amount_per_share_per_year": amount_per_share_per_year.quantize(
                Decimal("0.01")
            ),
        }

    @classmethod
    def _bids(cls, bidding_round, cache: dict):
        key = ("bidding_round_bids", bidding_round.id)
        if key not in cache:
            cache[key] = list(
                bidding_round.bids.select_related("product", "round__growing_period")
            )
        return cache[key]

    @classmethod
    def _items(cls, bidding_round, cache: dict):
        return cls._bids(bidding_round, cache)
