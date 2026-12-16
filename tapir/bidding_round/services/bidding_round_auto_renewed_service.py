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
from tapir.bidding_round.services.bidding_round_subscription_price_service import (
    BiddingRoundSubscriptionPriceService,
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
from tapir.wirgarten.utils import get_today, legal_status_is_association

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


class BiddingRoundAutoRenewedService:
    @classmethod
    def get_auto_renewed_subscriptions(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> list:
        """The non-bidder subscriptions of the round: the subscriptions that will be
        renewed (before the contracts are created) plus the non-bidder contracts the
        round has already created. Creating the contracts materialises the renewals,
        so they no longer count as "will be renewed"; this keeps the evaluation stable
        before and after the contracts are created.

        While the growing period has not started yet, any subscription of that period
        that no round has linked additionally counts as auto-renewed: it can only have
        been materialised outside the round (the daily automatic renewal task). This
        keeps the evaluation correct when the daily task runs before the round creates
        its contracts.
        """
        subscriptions = {}
        for (
            subscription
        ) in AutomaticSubscriptionRenewalService.get_subscriptions_that_will_be_renewed(
            reference_date=bidding_round.growing_period.start_date,
            cache=cache,
        ):
            subscriptions[subscription.id] = subscription

        # Filter by growing period (not by round), because several rounds can share a
        # season and any of them may have materialised the renewals.
        created_subscription_ids = list(
            BiddingRoundCreatedSubscription.objects.filter(
                round__growing_period_id=bidding_round.growing_period_id,
                is_bidder_contract=False,
            ).values_list("subscription_id", flat=True)
        )
        for subscription in Subscription.objects.filter(
            id__in=created_subscription_ids
        ).select_related("product", "product__type"):
            subscriptions[subscription.id] = subscription

        if bidding_round.growing_period.start_date > get_today(cache=cache):
            # The period has not started yet, so any existing subscription for it
            # that no round has linked was materialised outside the round (the
            # daily automatic renewal task). Linked subscriptions are covered
            # above, so this does not change once the round creates its contracts.
            linked_subscription_ids = set(
                BiddingRoundCreatedSubscription.objects.filter(
                    round__growing_period_id=bidding_round.growing_period_id,
                ).values_list("subscription_id", flat=True)
            )
            for subscription in (
                Subscription.objects.filter(
                    period=bidding_round.growing_period,
                    cancellation_ts__isnull=True,
                )
                .exclude(id__in=linked_subscription_ids)
                .select_related("product", "product__type")
            ):
                subscriptions[subscription.id] = subscription

        return list(subscriptions.values())

    @classmethod
    def get_auto_renewed_by_member(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> dict:
        return get_from_cache_or_compute(
            cache,
            ("bidding_round_auto_renewed", bidding_round.id),
            lambda: cls._compute_auto_renewed_by_member(bidding_round, cache),
        )

    @classmethod
    def _compute_auto_renewed_by_member(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> dict:
        """Auto-renewed members without a bid, with the reference amount they
        would contribute (month/year), the renewed products and the pickup
        location that gets reserved for the new period."""
        from tapir.bidding_round.services.bidding_round_financing_service import (
            BiddingRoundFinancingService,
        )

        bid_member_ids = set(bidding_round.bids.values_list("member_id", flat=True))
        product_type_ids = {bidding_round.product_type_id}
        subscriptions = cls.get_auto_renewed_subscriptions(bidding_round, cache)
        pickup_location_names = {
            pickup_location.id: pickup_location.name
            for pickup_location in PickupLocation.objects.all()
        }

        reference_date = bidding_round.growing_period.start_date
        rate = (
            BiddingRoundFinancingService.build_non_bidder_rate_per_share(
                bidding_round, cache
            )
            if bidding_round.average_bid_locked_at is not None
            else None
        )

        result = {}
        for subscription in subscriptions:
            if subscription.member_id in bid_member_ids:
                continue
            if subscription.product.type_id not in product_type_ids:
                continue
            reference_value = BiddingRoundReferenceValueService.get_reference_value(
                bidding_round, subscription.product, cache
            ) or Decimal("0")
            size = BiddingRoundBidAmountService.get_product_size(
                subscription.product, bidding_round, cache
            )
            entry = result.setdefault(
                subscription.member_id,
                {
                    "member_id": subscription.member_id,
                    "member_name": str(subscription.member),
                    "member_email": subscription.member.email,
                    "euro_per_year": Decimal("0"),
                    "euro_per_month": Decimal("0"),
                    "shares": Decimal("0"),
                    "items": [],
                    "monthly_reference": Decimal("0"),
                    "yearly_reference": Decimal("0"),
                },
            )
            if BiddingRoundSubscriptionPriceService.has_individual_price(subscription):
                expected_rate = subscription.price_override / (
                    size * subscription.quantity
                )
            else:
                expected_rate = max(reference_value, rate or Decimal("0"))
            entry["euro_per_year"] += expected_rate * size * subscription.quantity * 12
            entry["shares"] += size * subscription.quantity
            entry["items"].append(
                {
                    "product_type_name": subscription.product.type.name,
                    "product_name": subscription.product.name,
                    "quantity": subscription.quantity,
                }
            )
            if entry.get("pickup_location_id") is None:
                pickup_location_id = (
                    MemberPickupLocationGetter.get_member_pickup_location_id_from_cache(
                        member_id=subscription.member_id,
                        reference_date=reference_date,
                        cache=cache,
                    )
                )
                entry["pickup_location_id"] = pickup_location_id
                entry["pickup_location_name"] = pickup_location_names.get(
                    pickup_location_id
                )
        for entry in result.values():
            entry["euro_per_year"] = entry["euro_per_year"].quantize(Decimal("0.01"))
            entry["euro_per_month"] = (entry["euro_per_year"] / 12).quantize(
                Decimal("0.01")
            )
            entry["monthly_reference"] = entry["euro_per_month"]
            entry["yearly_reference"] = entry["euro_per_year"]

        for entry in result.values():
            entry["monthly_reference"] = entry["monthly_reference"].quantize(
                Decimal("0.01")
            )
            entry["yearly_reference"] = entry["yearly_reference"].quantize(
                Decimal("0.01")
            )

        return result

    @classmethod
    def get_auto_renewed_per_year(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> Decimal:
        return sum(
            (
                entry["euro_per_year"]
                for entry in cls.get_auto_renewed_by_member(
                    bidding_round, cache
                ).values()
            ),
            Decimal("0"),
        )

    @classmethod
    def _get_auto_renewed_contributions(
        cls, bidding_round: BiddingRound, cache: dict
    ) -> dict:
        from tapir.bidding_round.services.bidding_round_financing_service import (
            BiddingRoundFinancingService,
        )

        cache_key = ("bidding_round_auto_renewed_contributions", bidding_round.id)
        if cache_key in cache:
            return cache[cache_key]
        product_type_ids = {bidding_round.product_type_id}
        bid_member_ids = set(bidding_round.bids.values_list("member_id", flat=True))
        subscriptions = cls.get_auto_renewed_subscriptions(bidding_round, cache)

        rate = (
            BiddingRoundFinancingService.build_non_bidder_rate_per_share(
                bidding_round, cache
            )
            if bidding_round.average_bid_locked_at is not None
            else None
        )

        contributions = {}
        for subscription in subscriptions:
            if subscription.member_id in bid_member_ids:
                continue
            if subscription.product.type_id not in product_type_ids:
                continue
            reference_value = cls.get_reference_value(
                bidding_round, subscription.product, cache=cache
            )
            size = BiddingRoundBidAmountService.get_product_size(
                subscription.product, bidding_round, cache
            )
            product_type_id = subscription.product.type_id
            entry = contributions.setdefault(
                product_type_id, {"euro": Decimal("0"), "shares": Decimal("0")}
            )
            if BiddingRoundSubscriptionPriceService.has_individual_price(subscription):
                expected_rate = subscription.price_override / (
                    size * subscription.quantity
                )
            else:
                expected_rate = max(
                    reference_value or Decimal("0"), rate or Decimal("0")
                )
            entry["euro"] += expected_rate * size * subscription.quantity * 12
            entry["shares"] += size * subscription.quantity
        cache[cache_key] = contributions
        return contributions

    @classmethod
    def get_reference_value(
        cls, bidding_round: BiddingRound, product: Product, cache: dict
    ) -> Decimal:
        return BiddingRoundReferenceValueService.get_reference_value(
            bidding_round, product, cache
        ) or Decimal("0")

    @classmethod
    def get_auto_renewed_shares(cls, bidding_round, cache) -> Decimal:
        if not bidding_round.include_auto_renewed:
            return Decimal("0")
        return sum(
            (
                entry["shares"]
                for entry in cls._get_auto_renewed_contributions(
                    bidding_round, cache
                ).values()
            ),
            Decimal("0"),
        )
