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


class BiddingRoundEvaluationService:
    STATS_AMOUNT_KEYS = (
        "target_per_year",
        "reached_per_year",
        "deficit",
        "target_shares",
        "reached_shares",
        "shares_deficit",
    )
    AUTO_RENEWED_AMOUNT_KEYS = (
        "euro_per_year",
        "euro_per_month",
        "shares",
        "monthly_reference",
        "yearly_reference",
    )
    AVERAGE_BID_KEYS = (
        "target_per_year",
        "capacity_shares",
        "factor",
        "amount_per_month",
    )
    FINANCING_PROJECTION_AMOUNT_KEYS = (
        "target_per_year",
        "capacity_shares",
        "bid_shares",
        "auto_shares",
        "remaining_shares",
        "fixed_per_year",
        "auto_renew_per_year",
        "membership_per_year",
        "delivery_charge_per_year",
    )
    CONTRACT_AMOUNT_KEYS = (
        "standard_amount_per_month",
        "standard_amount_per_year",
        "contribution_amount_per_month",
        "contribution_amount_per_year",
        "amount_per_month",
        "amount_per_year",
        "bid_effective_amount",
        "non_bidder_floor_per_month",
        "previous_amount_per_month",
    )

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
        if bids_by_member_id is None:
            bids = list(bidding_round.bids.select_related("member", "product").all())
            bids_by_member_id = {bid.member_id: bid for bid in bids}
        else:
            bids = list(bids_by_member_id.values())
        if serialized_bids_by_member_id is None:
            serialized_bids_by_member_id = {}

        auto_renewed_by_member = {}
        if bidding_round.include_auto_renewed:
            auto_renewed_by_member = (
                BiddingRoundAutoRenewedService.get_auto_renewed_by_member(
                    bidding_round, cache=cache
                )
            )

        active_member_ids = set(bids_by_member_id.keys()) | set(
            auto_renewed_by_member.keys()
        )
        active_member_ids |= set(
            Subscription.objects.filter(
                period=bidding_round.growing_period,
                cancellation_ts__isnull=True,
            ).values_list("member_id", flat=True)
        )

        member_ids = cls._get_member_ids_for_filter(
            filter_, active_member_ids, bids_by_member_id, auto_renewed_by_member
        )
        members = (
            Member.objects.all()
            if member_ids is None
            else Member.objects.filter(id__in=member_ids)
        )

        entries = [
            {
                "member": member,
                "member_id": member.id,
                "member_name": f"{member.first_name} {member.last_name}",
                "has_bid": member.id in bids_by_member_id,
                "bid": serialized_bids_by_member_id.get(member.id),
                "is_active_in_contract_period": member.id in active_member_ids,
                "is_auto_renewed": member.id in auto_renewed_by_member,
                "auto_renewed_items": (
                    auto_renewed_by_member[member.id]["items"]
                    if member.id in auto_renewed_by_member
                    else []
                ),
                "auto_renewed_pickup_location_name": (
                    auto_renewed_by_member[member.id]["pickup_location_name"]
                    if member.id in auto_renewed_by_member
                    else None
                ),
                "auto_renewed_amount_per_year": (
                    auto_renewed_by_member[member.id]["euro_per_year"]
                    if member.id in auto_renewed_by_member
                    else None
                ),
                "auto_renewed_amount_per_month": (
                    auto_renewed_by_member[member.id]["euro_per_month"]
                    if member.id in auto_renewed_by_member
                    else None
                ),
            }
            for member in members
        ]
        entries = BiddingRoundViewService.filter_and_sort_members(
            entries, filter_, sort
        )

        return {
            "members": entries,
            "pickup_locations": cls._build_pickup_location_capacity(
                bidding_round,
                cache=cache,
                auto_renewed_by_member=auto_renewed_by_member,
                bids=bids,
            ),
        }

    @classmethod
    def _get_member_ids_for_filter(
        cls, filter_, active_member_ids, bids_by_member_id, auto_renewed_by_member
    ):
        if filter_ == "active_in_contract_period":
            return active_member_ids
        if filter_ == "has_bid":
            return set(bids_by_member_id)
        if filter_ == "auto_renewed":
            return set(auto_renewed_by_member)
        if filter_ == "no_bid":
            return active_member_ids - set(bids_by_member_id)
        return None

    @classmethod
    def _build_pickup_location_capacity(
        cls, bidding_round, cache, auto_renewed_by_member=None, bids=None
    ) -> list:
        cache_key = ("bidding_round_pickup_capacity", bidding_round.id)
        if cache_key in cache:
            return cache[cache_key]
        if bids is None:
            bids = list(bidding_round.bids.select_related("product").all())
        demand_by_location = cls._get_bid_demand_by_location(bidding_round, bids, cache)
        if bidding_round.include_auto_renewed:
            cls._add_auto_renewed_demand(
                demand_by_location, bidding_round, auto_renewed_by_member, cache
            )
        capacity_by_location = cls._get_capacity_by_location(
            [bidding_round.product_type_id]
        )

        result = [
            cls._build_pickup_location_capacity_entry(
                pickup_location, capacity_by_location, demand_by_location
            )
            for pickup_location in PickupLocation.objects.all()
        ]
        cache[cache_key] = result
        return result

    @classmethod
    def _get_bid_demand_by_location(cls, bidding_round, bids, cache) -> dict:
        reference_date = bidding_round.growing_period.start_date
        demand_by_location = {}
        for bid in bids:
            shares = (
                BiddingRoundBidAmountService.get_product_size(
                    bid.product, bidding_round, cache
                )
                * bid.quantity
            )
            pickup_location_id = (
                MemberPickupLocationGetter.get_member_pickup_location_id_from_cache(
                    member_id=bid.member_id,
                    reference_date=reference_date,
                    cache=cache,
                )
            )
            if pickup_location_id:
                demand_by_location[pickup_location_id] = (
                    demand_by_location.get(pickup_location_id, Decimal("0")) + shares
                )
        return demand_by_location

    @classmethod
    def _add_auto_renewed_demand(
        cls, demand_by_location, bidding_round, auto_renewed_by_member, cache
    ) -> None:
        if auto_renewed_by_member is None:
            auto_renewed_by_member = (
                BiddingRoundAutoRenewedService.get_auto_renewed_by_member(
                    bidding_round, cache=cache
                )
            )
        for entry in auto_renewed_by_member.values():
            pickup_location_id = entry.get("pickup_location_id")
            if not pickup_location_id:
                continue
            demand_by_location[pickup_location_id] = demand_by_location.get(
                pickup_location_id, Decimal("0")
            ) + entry.get("shares", Decimal("0"))

    @classmethod
    def _get_capacity_by_location(cls, product_type_ids) -> dict:
        capacity_by_location = {}
        for capability in PickupLocationCapability.objects.filter(
            product_type_id__in=product_type_ids
        ):
            capacity_by_location[capability.pickup_location_id] = (
                capacity_by_location.get(capability.pickup_location_id, Decimal("0"))
                + (capability.max_capacity or Decimal("0"))
            )
        return capacity_by_location

    @classmethod
    def _build_pickup_location_capacity_entry(
        cls, pickup_location, capacity_by_location, demand_by_location
    ) -> dict:
        capacity = capacity_by_location.get(pickup_location.id, Decimal("0"))
        demand = demand_by_location.get(pickup_location.id, Decimal("0"))
        return {
            "pickup_location": pickup_location,
            "capacity": capacity,
            "demand": demand,
            "fill_percent": float(demand / capacity * 100) if capacity else None,
        }

    @classmethod
    def build_public_pickup_location_utilization(cls, bidding_round, cache) -> dict:
        """Per-depot utilization of the current bidding round, keyed by pickup location
        id. Demand is derived from the bids' wishes and auto-renewed shares, capacity
        from the depot capabilities for the round's product type. Aggregate only, safe
        to expose publicly. Cached per round within the request cache.
        """
        cache_key = f"public_pickup_location_utilization_{bidding_round.id}"
        if cache_key in cache:
            return cache[cache_key]

        result = {}
        for entry in cls._build_pickup_location_capacity(bidding_round, cache=cache):
            pickup_location = entry["pickup_location"]
            capacity = entry["capacity"]
            demand = entry["demand"]
            result[pickup_location.id] = {
                "capacity": str(capacity),
                "demand": str(demand),
                "fill_percent": entry["fill_percent"],
                "is_full": capacity > 0 and demand >= capacity,
            }
        cache[cache_key] = result
        return result

    @classmethod
    def build_public_evaluation(cls, bidding_round, cache) -> dict:
        include_auto_renewed = bidding_round.include_auto_renewed
        projection = BiddingRoundFinancingService.build_financing_projection(
            bidding_round, cache, include_auto_renewed=include_auto_renewed
        )
        if bidding_round.average_bid_locked_at is not None:
            position = BiddingRoundFinancingService.get_default_position(
                bidding_round, cache
            )
            bid_reached_override = None
        else:
            position = Decimal("50")
            bid_reached_override = (
                BiddingRoundFinancingService.get_public_bid_reached_per_year(
                    bidding_round, cache
                )
            )
        financing = BiddingRoundFinancingService.build_current_financing(
            bidding_round,
            cache,
            position=position,
            include_auto_renewed=include_auto_renewed,
            projection=projection,
            bid_reached_override=bid_reached_override,
        )
        capacity_shares = BiddingRoundFinancingService.get_capacity_shares(
            bidding_round, cache
        )
        current_shares = BiddingRoundFinancingService.get_current_shares(
            bidding_round, cache
        ) + BiddingRoundAutoRenewedService.get_auto_renewed_shares(bidding_round, cache)
        return {
            "bidding_procedure": bidding_round.bidding_procedure,
            "bid_levels": bidding_round.bid_levels,
            "recommended_level": BiddingRoundFinancingService.get_recommended_level(
                bidding_round, cache
            ),
            "bid_range_position": float(position),
            "coverage_status": BiddingRoundFinancingService._get_coverage_status(
                financing["coverage_percent"]
            ),
            "target_per_year": str(
                BiddingRoundFinancingService.get_target_per_year(bidding_round)
            ),
            "capacity_shares": str(capacity_shares),
            "current_shares": str(current_shares),
            "utilization_percent": BiddingRoundFinancingService.get_utilization_percent(
                capacity_shares, current_shares
            ),
            "coverage_percent": financing["coverage_percent"],
            "bidder_average_per_month": str(
                BiddingRoundFinancingService.get_bidder_average_per_month(
                    bidding_round, position, cache=cache
                )
            ),
            "bidder_average_factor": str(
                BiddingRoundFinancingService.get_public_bidder_average_factor(
                    bidding_round, cache
                )
            ),
            "levels": BiddingRoundFinancingService.build_levels_evaluation(
                bidding_round, cache
            ),
        }

    @classmethod
    def _serialize_results_table_members(
        cls, results_table, position=None, *, cache: dict
    ) -> list:
        members = []
        for entry in results_table["members"]:
            member = entry["member"]
            members.append(
                {
                    "member_id": member.id,
                    "member_name": f"{member.first_name} {member.last_name}",
                    "member_email": member.email,
                    "has_bid": entry["has_bid"],
                    "is_active_in_contract_period": entry[
                        "is_active_in_contract_period"
                    ],
                    "is_auto_renewed": entry["is_auto_renewed"],
                    "auto_renewed_items": entry["auto_renewed_items"],
                    "auto_renewed_pickup_location_name": entry[
                        "auto_renewed_pickup_location_name"
                    ],
                    "auto_renewed_amount_per_year": (
                        str(entry["auto_renewed_amount_per_year"])
                        if entry["auto_renewed_amount_per_year"] is not None
                        else None
                    ),
                    "auto_renewed_amount_per_month": (
                        str(entry["auto_renewed_amount_per_month"])
                        if entry["auto_renewed_amount_per_month"] is not None
                        else None
                    ),
                    "bid": entry["bid"],
                }
            )
        return members

    @classmethod
    def _serialize_results_table_pickup_locations(cls, results_table) -> list:
        return [
            {
                "pickup_location_id": entry["pickup_location"].id,
                "pickup_location_name": entry["pickup_location"].name,
                "capacity": str(entry["capacity"]),
                "demand": str(entry["demand"]),
                "fill_percent": entry["fill_percent"],
            }
            for entry in results_table.get("pickup_locations", [])
        ]

    @classmethod
    def _build_bid_rows(cls, bids, position, cache):
        bids_by_member_id = {}
        serialized_bids_by_member_id = {}
        rows = []
        for bid in bids:
            serialized = BiddingRoundViewService.serialize_bid(
                bid, effective_position=position, cache=cache
            )
            bids_by_member_id[bid.member_id] = bid
            serialized_bids_by_member_id[bid.member_id] = serialized
            rows.append(cls._build_bid_row(bid, serialized))
        rows.sort(key=lambda row: row["member_name"].lower())
        return bids_by_member_id, serialized_bids_by_member_id, rows

    @classmethod
    def _build_bid_row(cls, bid, serialized) -> dict:
        return {
            "bid_id": bid.id,
            "member_id": bid.member_id,
            "member_name": str(bid.member),
            "email": bid.member.email,
            "pickup_location_name": serialized["pickup_location_name"],
            "product_id": bid.product_id,
            "product_name": bid.product.name,
            "quantity": bid.quantity,
            "amount_1": (str(bid.amount_1) if bid.amount_1 is not None else None),
            "amount_2": (str(bid.amount_2) if bid.amount_2 is not None else None),
            "amount_3": (str(bid.amount_3) if bid.amount_3 is not None else None),
            "entered_by_admin": bid.entered_by_admin,
            "admin_confirmed": (
                bid.admin_confirmed.isoformat() if bid.admin_confirmed else None
            ),
            "updated_at": (bid.updated_at.isoformat() if bid.updated_at else None),
            "effective_amount": serialized["effective_amount"],
            "amount_per_month": serialized["effective_amount"],
            "amount_per_year": serialized["total_per_year"],
        }

    @classmethod
    def _resolve_evaluation_position(
        cls, bidding_round, cache, position, bid_range_position
    ):
        if bid_range_position is not None:
            position = bid_range_position
        if position is None:
            position = BiddingRoundFinancingService.get_default_position(
                bidding_round, cache
            )
        return BiddingRoundBidAmountService.clamp_position(position)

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
        if include_auto_renewed is None:
            include_auto_renewed = bidding_round.include_auto_renewed
        position = cls._resolve_evaluation_position(
            bidding_round, cache, position, bid_range_position
        )
        default_position = BiddingRoundFinancingService.get_default_position(
            bidding_round, cache
        )

        stats = BiddingRoundFinancingService.build_stats(
            bidding_round,
            cache=cache,
            include_auto_renewed=include_auto_renewed,
            bid_range_position=position,
        )
        extra_positions = BiddingRoundFinancingService.build_extra_positions(
            bidding_round, cache
        )
        extra_reached_per_year = sum(
            (
                extra_position["reached_per_year"]
                for extra_position in extra_positions.values()
                if extra_position["applicable"]
            ),
            Decimal("0"),
        )
        totals = BiddingRoundFinancingService.build_totals(
            stats, extra_reached_per_year=extra_reached_per_year
        )

        auto_renewed = (
            BiddingRoundAutoRenewedService.get_auto_renewed_by_member(
                bidding_round, cache
            )
            if include_auto_renewed
            else {}
        )

        bids = list(
            bidding_round.bids.select_related(
                "member", "product", "round__growing_period"
            ).all()
        )
        bids_by_member_id, serialized_bids_by_member_id, rows = cls._build_bid_rows(
            bids, position, cache
        )

        results_table = cls.build_results_table(
            bidding_round,
            cache,
            bids_by_member_id=bids_by_member_id,
            serialized_bids_by_member_id=serialized_bids_by_member_id,
            filter_=filter_,
            sort=sort,
        )
        serialized_table = {
            "members": cls._serialize_results_table_members(
                results_table, position, cache=cache
            ),
            "pickup_locations": cls._serialize_results_table_pickup_locations(
                results_table
            ),
        }

        stats = [
            cls._stringify_mapping(entry, cls.STATS_AMOUNT_KEYS) for entry in stats
        ]
        totals = cls._stringify_mapping(totals, cls.STATS_AMOUNT_KEYS)
        extra_positions = {
            key: {
                **position_entry,
                "reached_per_year": str(position_entry["reached_per_year"]),
            }
            for key, position_entry in extra_positions.items()
        }
        auto_renewed_per_year_value = (
            sum(
                (entry["euro_per_year"] for entry in auto_renewed.values()),
                Decimal("0"),
            )
            if include_auto_renewed
            else Decimal("0")
        )
        reachable_per_year = (
            BiddingRoundFinancingService._get_reached_per_year(
                bidding_round, position, cache
            )
            + auto_renewed_per_year_value
        )
        auto_renewed = {
            member_id: cls._stringify_mapping(entry, cls.AUTO_RENEWED_AMOUNT_KEYS)
            for member_id, entry in auto_renewed.items()
        }
        average_bid = cls._stringify_mapping(
            BiddingRoundFinancingService.build_average_bid(bidding_round, cache),
            cls.AVERAGE_BID_KEYS,
        )
        financing_projection = cls._stringify_mapping(
            BiddingRoundFinancingService.build_financing_projection(
                bidding_round,
                cache=cache,
                include_auto_renewed=include_auto_renewed,
            ),
            cls.FINANCING_PROJECTION_AMOUNT_KEYS,
        )
        contracts = [
            cls._stringify_mapping(row, cls.CONTRACT_AMOUNT_KEYS)
            for row in BiddingRoundContractRowService.serialize_contracts(
                bidding_round,
                cache,
                position=default_position,
                bids_by_member_id=bids_by_member_id,
            )
        ]
        from tapir.bidding_round.services.bidding_round_standard_price_service import (
            BiddingRoundStandardPriceService,
        )

        standard_prices_aligned = (
            BiddingRoundStandardPriceService.are_standard_prices_aligned(
                bidding_round, cache
            )
        )

        return {
            "display_name": BiddingRoundViewService.get_display_name(cache),
            "bidding_procedure": bidding_round.bidding_procedure,
            "bid_levels": bidding_round.bid_levels,
            "round_product_type_id": bidding_round.product_type_id,
            "include_auto_renewed": include_auto_renewed,
            "update_existing_contracts": bidding_round.update_existing_contracts,
            "auto_renewed_enabled": (
                bidding_round.include_auto_renewed
                and BiddingRoundViewService.is_auto_renewal_enabled(cache)
            ),
            "auto_renewed_per_year": str(auto_renewed_per_year_value),
            "auto_renewed": list(auto_renewed.values()),
            "extra_positions": extra_positions,
            "stats": stats,
            "totals": totals,
            "average_bid": average_bid,
            "financing_projection": financing_projection,
            "results_table": serialized_table,
            "biddable_product": BiddingRoundViewService.build_biddable_product(
                bidding_round, cache
            ),
            "pickup_locations": BiddingRoundViewService.build_pickup_locations(
                bidding_round, cache
            ),
            "bid_options": BiddingRoundViewService.build_bid_options(cache),
            "non_bidder_factor": str(
                BiddingRoundFinancingService.get_non_bidder_factor(bidding_round, cache)
            ),
            "bid_range_position": float(position),
            "recommended_level": BiddingRoundFinancingService.get_recommended_level(
                bidding_round, cache, include_auto_renewed
            ),
            "coverage_status": BiddingRoundFinancingService.get_coverage_status(
                bidding_round,
                position,
                include_auto_renewed=include_auto_renewed,
                cache=cache,
            ),
            "levels": BiddingRoundFinancingService.build_levels_evaluation(
                bidding_round, cache, include_auto_renewed
            ),
            "target_per_year": str(
                BiddingRoundFinancingService.get_target_per_year(bidding_round)
            ),
            "reached_per_year": str(reachable_per_year),
            "coverage_percent": BiddingRoundFinancingService.get_coverage_percent(
                bidding_round,
                position,
                include_auto_renewed=include_auto_renewed,
                cache=cache,
            ),
            "average_bid_locked_at": (
                bidding_round.average_bid_locked_at.isoformat()
                if bidding_round.average_bid_locked_at
                else None
            ),
            "locked_bid_range_position": (
                str(bidding_round.locked_bid_range_position)
                if bidding_round.locked_bid_range_position is not None
                else None
            ),
            "locked_average_bid_rounding": str(
                bidding_round.locked_average_bid_rounding
            ),
            "standard_prices_aligned": standard_prices_aligned,
            "locked_surcharge_percent": str(bidding_round.locked_surcharge_percent),
            "locked_surcharge_on_bids": bidding_round.locked_surcharge_on_bids,
            "locked_surcharge_on_average": bidding_round.locked_surcharge_on_average,
            "bidder_count": BiddingRoundFinancingService.get_bidder_count(
                bidding_round
            ),
            "unconfirmed_bid_count": bidding_round.bids.filter(
                admin_confirmed__isnull=True
            ).count(),
            "bidder_average_per_month": str(
                BiddingRoundFinancingService.get_bidder_average_per_month(
                    bidding_round, position, cache=cache
                )
            ),
            "bids": rows,
            "contracts_created_at": (
                bidding_round.contracts_created_at.isoformat()
                if bidding_round.contracts_created_at
                else None
            ),
            "growing_period_id": bidding_round.growing_period_id,
            "contracts": contracts,
        }

    @staticmethod
    def _stringify_mapping(mapping, keys) -> dict:
        return {
            key: (None if value is None else (str(value) if key in keys else value))
            for key, value in mapping.items()
        }
