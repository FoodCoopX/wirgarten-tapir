import datetime
import random
from collections import Counter
from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.accounts.models import TapirUser
from tapir.bidding_round.config import (
    BIDDING_ROUND_PROCEDURE_BID_RANGE,
    BIDDING_ROUND_PROCEDURE_SIMPLE,
)
from tapir.bidding_round.services.bid_input import BidInput
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.services.bidding_round_standard_price_service import (
    BiddingRoundStandardPriceService,
)
from tapir.bidding_round.services.contract_creator import ContractCreator
from tapir.bidding_round.services.bidding_round_stats_service import (
    BiddingRoundStatsService,
)
from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.bidding_round.services.product_size_service import ProductSizeService
from tapir.bidding_round.services.round_config import RoundPriceInput
from tapir.configuration.models import TapirParameter
from tapir.configuration.parameter import get_parameter_value
from tapir.utils.services.test_data_generation.constants import (
    HARVEST_SHARE_PRODUCT_TYPE_NAME,
)
from tapir.wirgarten.models import (
    GrowingPeriod,
    Product,
    ProductType,
    Subscription,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.utils.config import Organization
from tapir.utils.services.test_data_generation.vierlande_generator import (
    VierlandeGenerator,
)
from tapir.wirgarten.utils import get_now, get_today

REFERENCE_VALUE_PER_SIZE = Decimal("80.00")
MIN_AMOUNT_BELOW_REFERENCE_PRICE = Decimal("20.00")
TARGET_AMOUNT_PER_YEAR = VierlandeGenerator.BIDDING_ROUND_TARGET_AMOUNT_PER_YEAR
TARGET_COVERAGE_RATIO = Decimal("0.91")
# The amounts of a bid fan out around a central value that sits slightly above
# the reference value: the middle level (yellow) or the midpoint of the bid
# range averages ~3 % above the catalog price, the lower level (green) reaches
# down towards the minimum amount and the upper level (red) goes above the
# reference value. Drawn per product from a triangular distribution, so that
# most bids cluster near the reference while a few reach the edges.
BID_CENTRAL_FACTOR_MIN = Decimal("0.80")
BID_CENTRAL_FACTOR_MAX = Decimal("1.25")
BID_CENTRAL_FACTOR_MODE = Decimal("1.04")
BID_SPREAD_FACTOR_MIN = Decimal("0.03")
BID_SPREAD_FACTOR_MAX = Decimal("0.18")
BID_AMOUNT_RANDOM_SEED = "bidding_round_bid_amounts"
BIDDER_RATIO = 0.6
BIDDER_RATIO_WITHOUT_RENEWAL = 0.9
AUTO_RENEW_RATIO = 0.3
RANDOM_SEED = "bidding_round"
ADMIN_USERNAME = "roberto.cortes"


class BiddingRoundGenerator:
    """Creates the demo rounds for the next growing period.

    One active simple round, one closed bid-range round and one closed
    three-level round. Every bid is drawn per member and product: the middle
    amount sits slightly above the catalog price, the lower amount reaches down
    towards the minimum amount and the upper amount goes above the reference.
    The bidders are chosen deterministically and every share size gets at
    least one bid.
    """

    @classmethod
    def generate_bidding_round(
        cls, cache: dict | None = None, organization: Organization | None = None
    ) -> None:
        cache = cache or {}

        for key in (
            ParameterKeys.BIDDING_ROUND_ENABLED,
            ParameterKeys.BIDDING_ROUND_URL_ENABLED,
        ):
            TapirParameter.objects.filter(key=key).update(value=True)

        today = get_today(cache=cache)
        now = get_now(cache=cache)
        growing_period = (
            GrowingPeriod.objects.filter(start_date__gt=today)
            .order_by("start_date")
            .first()
            or GrowingPeriod.objects.order_by("start_date").last()
        )
        current_period = (
            GrowingPeriod.objects.filter(start_date__lte=today, end_date__gte=today)
            .order_by("start_date")
            .first()
        )
        product_type = ProductType.objects.filter(
            name=HARVEST_SHARE_PRODUCT_TYPE_NAME
        ).first()
        if growing_period is None or current_period is None or product_type is None:
            return None

        products = list(Product.objects.filter(type=product_type, deleted=False))
        if not products:
            return None

        subscriptions = list(
            Subscription.objects.filter(
                period=current_period,
                product__type=product_type,
                product__deleted=False,
                cancellation_ts__isnull=True,
            ).select_related("product", "member")
            # A stable order, so one bid per member always uses the same product
            # when a member has several harvest share subscriptions.
            .order_by("member__email", "product__name", "quantity")
        )
        if not subscriptions:
            return None

        assignments = cls._build_bidder_assignments(
            subscriptions, current_period, product_type, now, cache
        )
        if not assignments:
            return None

        prices = cls._build_prices(products, growing_period, cache)
        reference_by_product_id = {
            price.product_id: price.reference_value for price in prices
        }
        min_amount_by_product_id = {
            price.product_id: price.min_amount for price in prices
        }
        bid_amount_random = random.Random(BID_AMOUNT_RANDOM_SEED)

        year = growing_period.start_date.year
        start_at = now - datetime.timedelta(days=1)
        end_at = now + datetime.timedelta(days=30)

        bid_range_round = BiddingRoundService.create_round(
            growing_period=growing_period,
            name=f"Beitragsrunde {year} - Gebotsspanne",
            start_at=start_at,
            end_at=end_at,
            product_type_id=product_type.id,
            target_amount_per_year=TARGET_AMOUNT_PER_YEAR,
            prices=prices,
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE,
            bid_levels=2,
            include_auto_renewed=True,
            update_existing_contracts=True,
            cache=cache,
        )
        BiddingRoundService.start_round(bid_range_round, cache=cache)

        bid_range_amounts = cls._random_amounts(
            assignments,
            reference_by_product_id,
            min_amount_by_product_id,
            (1, 3),
            bid_amount_random,
        )
        cls._save_bids(bid_range_round, assignments, bid_range_amounts, cache=cache)

        projection = BiddingRoundStatsService.build_financing_projection(
            bid_range_round, cache={}, include_auto_renewed=True
        )
        fixed_per_year = (
            projection["auto_renew_per_year"]
            + projection["delivery_charge_per_year"]
            + projection["membership_per_year"]
        )
        target_amount_per_year = cls._get_target_amount_per_year(
            organization=organization,
            assignments=assignments,
            fixed_per_year=fixed_per_year,
            reference_by_product_id=reference_by_product_id,
        )
        cls._apply_target_amount_per_year(bid_range_round, target_amount_per_year)

        simple_three_level_amounts = cls._random_amounts(
            assignments,
            reference_by_product_id,
            min_amount_by_product_id,
            (1, 2, 3),
            bid_amount_random,
        )
        simple_one_level_amounts = cls._random_amounts(
            assignments,
            reference_by_product_id,
            min_amount_by_product_id,
            (2,),
            bid_amount_random,
        )

        cls._save_bids(bid_range_round, assignments, bid_range_amounts, cache=cache)
        BiddingRoundService.close_round(bid_range_round, cache=cache)

        empty_bid_range_round = BiddingRoundService.create_round(
            growing_period=growing_period,
            name=f"Beitragsrunde {year} - Gebotsspanne (noch ohne Gebote)",
            start_at=start_at,
            end_at=end_at,
            product_type_id=product_type.id,
            target_amount_per_year=target_amount_per_year,
            prices=prices,
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE,
            bid_levels=2,
            include_auto_renewed=True,
            update_existing_contracts=True,
            cache=cache,
        )
        BiddingRoundService.start_round(empty_bid_range_round, cache=cache)
        BiddingRoundService.close_round(empty_bid_range_round, cache=cache)

        levels_round = BiddingRoundService.create_round(
            growing_period=growing_period,
            name=f"Beitragsrunde {year} - Stufen",
            start_at=start_at,
            end_at=end_at,
            product_type_id=product_type.id,
            target_amount_per_year=target_amount_per_year,
            prices=prices,
            bidding_procedure=BIDDING_ROUND_PROCEDURE_SIMPLE,
            bid_levels=3,
            include_auto_renewed=True,
            update_existing_contracts=True,
            cache=cache,
        )
        BiddingRoundService.start_round(levels_round, cache=cache)
        cls._save_bids(
            levels_round, assignments, simple_three_level_amounts, cache=cache
        )
        BiddingRoundService.close_round(levels_round, cache=cache)

        bidding_round = BiddingRoundService.create_round(
            growing_period=growing_period,
            name=f"Beitragsrunde {year}",
            start_at=start_at,
            end_at=end_at,
            product_type_id=product_type.id,
            target_amount_per_year=target_amount_per_year,
            prices=prices,
            bidding_procedure=BIDDING_ROUND_PROCEDURE_SIMPLE,
            bid_levels=1,
            include_auto_renewed=True,
            update_existing_contracts=True,
            cache=cache,
        )
        BiddingRoundService.start_round(bidding_round, cache=cache)
        cls._save_bids(
            bidding_round, assignments, simple_one_level_amounts, cache=cache
        )

        cls._create_demo_contracts(bid_range_round, cache=cache)

        return bidding_round

    @classmethod
    def _build_bidder_assignments(
        cls,
        subscriptions,
        current_period,
        product_type: ProductType,
        now,
        cache: dict,
    ) -> list[dict]:
        subscriptions_by_member_id = {}
        for subscription in subscriptions:
            subscriptions_by_member_id.setdefault(subscription.member_id, subscription)

        # Sort by a stable key (the generated users keep their email across rebuilds),
        # not by the random nanoid id, so the seeded shuffle picks the same members
        # every time the demo data is generated.
        member_ids = sorted(
            subscriptions_by_member_id,
            key=lambda member_id: subscriptions_by_member_id[member_id].member.email,
        )
        random_generator = random.Random(RANDOM_SEED)
        random_generator.shuffle(member_ids)

        automatic_renewal_enabled = cls._is_automatic_renewal_enabled(cache)
        bidder_ratio = (
            BIDDER_RATIO if automatic_renewal_enabled else BIDDER_RATIO_WITHOUT_RENEWAL
        )
        auto_renew_ratio = (
            AUTO_RENEW_RATIO if automatic_renewal_enabled else Decimal("0")
        )
        bidder_count = int(len(member_ids) * bidder_ratio)
        auto_renew_count = int(len(member_ids) * auto_renew_ratio)
        bidder_ids = set(member_ids[:bidder_count])
        cls._ensure_bid_per_product(bidder_ids, member_ids, subscriptions_by_member_id)
        remaining_ids = [
            member_id for member_id in member_ids if member_id not in bidder_ids
        ]
        free_ids = set(remaining_ids[auto_renew_count:])

        if free_ids:
            # Cancel not only the current subscription but also the ones the member
            # already has for the next periods, so the "does not renew" members really
            # disappear from the round's period instead of counting as auto-renewed.
            Subscription.objects.filter(
                member_id__in=free_ids,
                period__start_date__gte=current_period.start_date,
                product__type=product_type,
                cancellation_ts__isnull=True,
            ).update(cancellation_ts=now)

        assignments = []
        for member_id in member_ids:
            if member_id not in bidder_ids:
                continue
            subscription = subscriptions_by_member_id[member_id]
            assignments.append(
                {
                    "member": subscription.member,
                    "product": subscription.product,
                    "quantity": subscription.quantity,
                }
            )
        return assignments

    @classmethod
    def _ensure_bid_per_product(
        cls,
        bidder_ids: set[str],
        member_ids: list[str],
        subscriptions_by_member_id: dict,
    ) -> None:
        """Make sure every product with subscribers also has at least one bid.

        The bidder selection is random, so a product with a single subscription
        (Vierlande's "sehr groß") would otherwise often have no bid at all. The
        member taken in replaces a bidder whose product keeps at least one bid.
        """
        product_by_member_id = {
            member_id: subscription.product.name
            for member_id, subscription in subscriptions_by_member_id.items()
        }
        bidders_by_product = Counter(
            product_by_member_id[member_id] for member_id in bidder_ids
        )
        for product_name in sorted(set(product_by_member_id.values())):
            if bidders_by_product[product_name] > 0:
                continue
            candidate = next(
                member_id
                for member_id in member_ids
                if member_id not in bidder_ids
                and product_by_member_id[member_id] == product_name
            )
            donor = cls._find_bid_donor(
                bidder_ids, member_ids, product_by_member_id, bidders_by_product
            )
            if donor is not None:
                bidder_ids.remove(donor)
                bidders_by_product[product_by_member_id[donor]] -= 1
            bidder_ids.add(candidate)
            bidders_by_product[product_name] += 1

    @staticmethod
    def _find_bid_donor(
        bidder_ids: set[str],
        member_ids: list[str],
        product_by_member_id: dict[str, str],
        bidders_by_product: Counter,
    ) -> str | None:
        for member_id in reversed(member_ids):
            if (
                member_id in bidder_ids
                and bidders_by_product[product_by_member_id[member_id]] > 1
            ):
                return member_id
        return None

    @classmethod
    def _build_prices(
        cls, products, growing_period: GrowingPeriod, cache: dict
    ) -> list[RoundPriceInput]:
        return [
            cls._build_price(product, growing_period, cache) for product in products
        ]

    @classmethod
    def _build_price(
        cls, product: Product, growing_period: GrowingPeriod, cache: dict
    ) -> RoundPriceInput:
        reference = BiddingRoundReferenceValueService.get_catalog_reference_value(
            product, growing_period, cache
        )
        if reference is None:
            reference = REFERENCE_VALUE_PER_SIZE.quantize(Decimal("0.01"))
        min_amount = max(
            Decimal("0.00"),
            (reference - MIN_AMOUNT_BELOW_REFERENCE_PRICE).quantize(Decimal("0.01")),
        )
        return RoundPriceInput(
            product_id=product.id,
            reference_value=reference,
            min_amount=min_amount,
            size=cls._get_size_or_one(product, growing_period, cache),
        )

    @classmethod
    def _apply_target_amount_per_year(
        cls, bidding_round: BiddingRound, target_amount_per_year: Decimal
    ) -> None:
        if target_amount_per_year == TARGET_AMOUNT_PER_YEAR:
            return
        bidding_round.target_amount_per_year = target_amount_per_year
        bidding_round.save(update_fields=["target_amount_per_year", "updated_at"])

    @classmethod
    def _get_size_or_one(
        cls, product: Product, growing_period: GrowingPeriod, cache: dict
    ) -> Decimal:
        size = ProductSizeService.get_size(product, growing_period, cache)
        return size if size is not None else Decimal("1")

    @classmethod
    def _is_automatic_renewal_enabled(cls, cache: dict) -> bool:
        try:
            return bool(
                get_parameter_value(
                    ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
                )
            )
        except KeyError:
            return False

    @classmethod
    def _get_target_amount_per_year(
        cls,
        organization: Organization | None,
        assignments: list[dict],
        fixed_per_year: Decimal,
        reference_by_product_id: dict[str, Decimal],
    ) -> Decimal:
        if organization is Organization.VIERLANDE:
            return VierlandeGenerator.get_bidding_round_target_amount_per_year()
        reference_per_year = sum(
            (
                reference_by_product_id[assignment["product"].id]
                * assignment["quantity"]
                * Decimal("12")
                for assignment in assignments
            ),
            Decimal("0"),
        )
        return ((reference_per_year + fixed_per_year) / TARGET_COVERAGE_RATIO).quantize(
            Decimal("0.01")
        )

    @classmethod
    def _random_amounts(
        cls,
        assignments: list[dict],
        reference_by_product_id: dict[str, Decimal],
        min_amount_by_product_id: dict[str, Decimal | None],
        levels: tuple[int, ...],
        random_generator: random.Random,
    ) -> list[tuple[Decimal, ...]]:
        return [
            cls._bid_amounts(
                reference_by_product_id[assignment["product"].id],
                min_amount_by_product_id.get(assignment["product"].id),
                levels,
                random_generator,
            )
            for assignment in assignments
        ]

    @classmethod
    def _bid_amounts(
        cls,
        reference: Decimal,
        min_amount: Decimal | None,
        levels: tuple[int, ...],
        random_generator: random.Random,
    ) -> tuple[Decimal, ...]:
        """The amounts of one bid: a central value slightly above the reference
        and a spread below and above it, clamped to the minimum amount."""
        minimum = min_amount if min_amount is not None else Decimal("0.00")
        central_factor = max(
            cls._draw_central_factor(random_generator),
            minimum / reference if reference > 0 else Decimal("0"),
        )
        spread_factor = Decimal(
            str(
                random_generator.uniform(
                    float(BID_SPREAD_FACTOR_MIN), float(BID_SPREAD_FACTOR_MAX)
                )
            )
        )
        central = cls._clamp_amount(reference * central_factor, minimum)
        lower = cls._clamp_amount(reference * (central_factor - spread_factor), minimum)
        upper = cls._clamp_amount(reference * (central_factor + spread_factor), minimum)
        amounts = {1: lower, 2: central, 3: upper}
        return tuple(amounts[level] for level in levels)

    @classmethod
    def _draw_central_factor(cls, random_generator: random.Random) -> Decimal:
        return Decimal(
            str(
                random_generator.triangular(
                    float(BID_CENTRAL_FACTOR_MIN),
                    float(BID_CENTRAL_FACTOR_MAX),
                    float(BID_CENTRAL_FACTOR_MODE),
                )
            )
        )

    @classmethod
    def _clamp_amount(cls, amount: Decimal, minimum: Decimal) -> Decimal:
        return max(amount, minimum).quantize(Decimal("0.01"))

    @classmethod
    def _save_bids(
        cls,
        bidding_round: BiddingRound,
        assignments: list[dict],
        amounts: list[tuple[Decimal, ...]],
        cache: dict,
    ) -> None:
        for assignment, level_amounts in zip(assignments, amounts):
            bid_input = BidInput(
                product_id=assignment["product"].id,
                quantity=assignment["quantity"],
                amount_1=level_amounts[0],
            )
            if bidding_round.bid_levels > 1:
                bid_input = BidInput(
                    product_id=assignment["product"].id,
                    quantity=assignment["quantity"],
                    amount_1=level_amounts[0],
                    amount_2=level_amounts[1],
                    amount_3=(
                        level_amounts[2] if bidding_round.bid_levels > 2 else None
                    ),
                )
            BiddingRoundService.save_bid(
                assignment["member"],
                bidding_round,
                bid_input,
                cache=cache,
                send_mail=False,
            )

    @classmethod
    def _create_demo_contracts(cls, bidding_round: BiddingRound, cache: dict) -> None:
        """Apply the closed bid-range round so the member reset can be tried out.

        Locks and aligns the prices, confirms every bid and creates the
        contracts. That fills the contract list with created subscriptions and
        records the solidarity contribution changes the reset would revert, so
        the round shows both the "Alle zurücksetzen" action and the per-member
        reset on its contract rows.
        """
        if bidding_round.contracts_created_at is not None:
            return
        BiddingRoundService.lock_average_bid(
            bidding_round,
            position=0,
            surcharge_percent=0,
            surcharge_on_bids=False,
            surcharge_on_average=False,
            cache=cache,
        )
        BiddingRoundStandardPriceService.align_standard_prices(
            bidding_round, cache=cache
        )
        bidding_round.bids.update(admin_confirmed=get_now(cache=cache))
        actor = TapirUser.objects.filter(username=ADMIN_USERNAME).first()
        try:
            result = ContractCreator.create_contracts_from_bids(
                bidding_round,
                cache=cache,
                bid_ids=None,
                create_auto_renewed_contracts=False,
                actor=actor,
            )
        except ValidationError as error:
            print(
                f"  Could not create demo contracts for the bid-range round "
                f"(member reset not demonstrable): {error}"
            )
            return
        print(
            f"  Created contracts from the closed bid-range round to demonstrate "
            f"the member reset: {len(result.subscriptions)} subscriptions, "
            f"{len(result.errors)} errors."
        )
