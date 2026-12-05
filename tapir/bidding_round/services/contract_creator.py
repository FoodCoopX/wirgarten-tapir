import logging
from dataclasses import dataclass
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from tapir.accounts.models import TapirUser
from tapir.bidding_round.config import BIDDING_ROUND_STATUS_CLOSED
from tapir.bidding_round.models import (
    Bid,
    BiddingRound,
    BiddingRoundCreatedSubscription,
    BiddingRoundMemberSoliChange,
)
from tapir.bidding_round.services.bidding_round_reference_value_service import (
    BiddingRoundReferenceValueService,
)
from tapir.bidding_round.services.bidding_round_stats_service import (
    BiddingRoundStatsService,
)
from tapir.bidding_round.services.bidding_round_standard_price_service import (
    BiddingRoundStandardPriceService,
)
from tapir.bidding_round.services.bidding_round_subscription_price_service import (
    BiddingRoundSubscriptionPriceService,
)
from tapir.bidding_round.services.price_rounding_service import PriceRoundingService
from tapir.bidding_round.services.non_bidder_contribution_service import (
    NonBidderContributionService,
)
from tapir.bidding_round.services.member_reset_service import MemberResetService
from tapir.payments.services.mandate_reference_provider import (
    MandateReferenceProvider,
)
from tapir.solidarity_contribution.services.member_solidarity_contribution_service import (
    MemberSolidarityContributionService,
    SolidarityContributionChange,
)
from tapir.subscriptions.services.automatic_subscription_renewal_service import (
    AutomaticSubscriptionRenewalService,
)
from tapir.subscriptions.services.notice_period_manager import NoticePeriodManager
from tapir.subscriptions.services.subscription_price_calculator import (
    SubscriptionPriceCalculator,
)
from tapir.wirgarten.forms.subscription import cancel_or_delete_subscriptions
from tapir.wirgarten.models import GrowingPeriod, Member, Product, Subscription
from tapir.wirgarten.utils import get_now, get_today

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ContractCreationError:
    bid_id: str
    member: Member
    error: str
    product_name: str = ""


@dataclass(frozen=True)
class ContractCreationResult:
    errors: list[ContractCreationError]
    subscriptions: list[Subscription]


class ContractCreator:
    @classmethod
    def _validate_can_create_contracts(cls, bidding_round: BiddingRound) -> None:
        if bidding_round.status != BIDDING_ROUND_STATUS_CLOSED:
            raise ValidationError(
                _("Verträge können erst nach Ende der Beitragsrunde erstellt werden.")
            )
        # Handled members are skipped individually; the round can be re-run for
        # the members whose state was reset.
        other_round_with_contracts = BiddingRound.objects.filter(
            growing_period=bidding_round.growing_period,
            contracts_created_at__isnull=False,
        ).exclude(pk=bidding_round.pk)
        if other_round_with_contracts.exists():
            raise ValidationError(
                _(
                    "Für diese Periode wurden bereits Verträge aus einer anderen Beitragsrunde erstellt."
                )
            )
        if bidding_round.average_bid_locked_at is None:
            raise ValidationError(
                _(
                    "Das durchschnittliche Gebot muss fixiert sein, bevor Verträge erstellt werden können."
                )
            )

    @classmethod
    @transaction.atomic
    def create_contracts_from_bids(
        cls,
        bidding_round: BiddingRound,
        cache: dict,
        bid_ids: list[str] | None,
        create_auto_renewed_contracts: bool,
        actor: TapirUser | None = None,
        auto_renewed_member_ids: list[str] | None = None,
        round_prices_to_half_euro: bool = True,
    ) -> ContractCreationResult:
        cls._validate_can_create_contracts(bidding_round)
        if not BiddingRoundStandardPriceService.are_standard_prices_aligned(
            bidding_round, cache
        ):
            raise ValidationError(
                _(
                    "Die Preise der Anteilsgrößen müssen an das gesperrte Durchschnittsgebot angeglichen werden, bevor Verträge erstellt werden können."
                )
            )

        bids = bidding_round.bids.select_related("member", "product")
        if bid_ids:
            bids = bids.filter(id__in=bid_ids)

        bids = [
            bid
            for bid in bids
            if not MemberResetService.member_handled(bidding_round, bid.member)
        ]
        unconfirmed_bids = [bid for bid in bids if bid.admin_confirmed is None]
        if unconfirmed_bids:
            raise ValidationError(
                _(
                    "Alle ausgewählten Gebote müssen bestätigt sein, bevor Verträge erstellt werden können. Noch unbestätigt: %(names)s"
                )
                % {"names": ", ".join(str(bid.member) for bid in unconfirmed_bids)}
            )
        capacity_errors = BiddingRoundStatsService.get_capacity_exceeded_errors(
            bidding_round, cache
        )
        if capacity_errors:
            raise ValidationError(" ".join(capacity_errors))

        position = BiddingRoundStatsService.get_default_position(
            bidding_round, cache=cache
        )

        errors: list[ContractCreationError] = []
        created_subscriptions: list[Subscription] = []
        for bid in bids:
            try:
                with transaction.atomic():
                    created_subscriptions.extend(
                        cls.apply_bid_contracts(
                            bidding_round,
                            bid,
                            position,
                            actor,
                            cache,
                            round_prices_to_half_euro=round_prices_to_half_euro,
                        )
                    )
            except ValidationError as error:
                errors.append(
                    ContractCreationError(
                        bid_id=bid.id,
                        member=bid.member,
                        error=str(error),
                        product_name=cls._get_bid_product_type_names(bid),
                    )
                )

        handled_member_ids = set()
        if create_auto_renewed_contracts:
            created_subscriptions.extend(
                cls._create_auto_renewed_contracts(
                    bidding_round,
                    cache=cache,
                    member_ids=auto_renewed_member_ids,
                    actor=actor,
                    handled_member_ids=handled_member_ids,
                    round_prices_to_half_euro=round_prices_to_half_euro,
                )
            )

        if created_subscriptions:
            NonBidderContributionService.apply_non_bidder_contributions(
                bidding_round,
                actor=actor,
                cache=cache,
                exclude_member_ids=handled_member_ids,
                round_prices_to_half_euro=round_prices_to_half_euro,
            )
            if bidding_round.contracts_created_at is None:
                bidding_round.contracts_created_at = get_now(cache=cache)
                bidding_round.save(update_fields=["contracts_created_at", "updated_at"])

        logger.info(
            "Bidding round %s contract creation by %s: %s subscriptions created, %s errors",
            bidding_round.id,
            getattr(actor, "id", actor),
            len(created_subscriptions),
            len(errors),
        )
        return ContractCreationResult(
            errors=errors, subscriptions=created_subscriptions
        )

    @classmethod
    def check_contracts_from_bids(cls, bidding_round, cache, bid_ids=None) -> list:
        """Pre-check: returns one entry per bid that cannot be turned into a
        contract, without writing anything.

        A bid is rejected when it is not confirmed yet or when the round's bids
        and auto-renewals exceed the share or pickup location capacity.
        """
        bids = list(bidding_round.bids.select_related("member", "product").all())
        if bid_ids:
            selected_ids = {str(bid_id) for bid_id in bid_ids}
            bids = [bid for bid in bids if str(bid.id) in selected_ids]
        bids = [
            bid
            for bid in bids
            if not MemberResetService.member_handled(bidding_round, bid.member)
        ]

        capacity_errors = BiddingRoundStatsService.get_capacity_exceeded_errors(
            bidding_round, cache
        )
        if capacity_errors and bids:
            first_bid = bids[0]
            errors = [
                {
                    "bid_id": first_bid.id,
                    "member": first_bid.member,
                    "error": " ".join(capacity_errors),
                    "product_name": cls._get_bid_product_type_names(first_bid),
                }
            ]
        else:
            errors = []

        for bid in bids:
            if bid.admin_confirmed is None:
                errors.append(
                    {
                        "bid_id": bid.id,
                        "member": bid.member,
                        "error": str(
                            _(
                                "Das Gebot ist noch nicht bestätigt und kann noch nicht in einen Vertrag überführt werden."
                            )
                        ),
                        "product_name": cls._get_bid_product_type_names(bid),
                    }
                )
        return errors

    @classmethod
    def _get_bid_product_type_names(cls, bid) -> str:
        return bid.product.type.name

    @classmethod
    def _create_auto_renewed_contracts(
        cls,
        bidding_round: BiddingRound,
        cache: dict,
        member_ids=None,
        actor=None,
        handled_member_ids=None,
        round_prices_to_half_euro: bool = True,
    ) -> list[Subscription]:
        context = cls._build_auto_renewal_context(bidding_round, member_ids, cache)
        if context is None:
            return []
        bid_member_ids, product_type_id, selected_member_ids, subscriptions = context

        created = []
        for subscription in subscriptions:
            if not cls._should_renew_subscription(
                subscription,
                bid_member_ids,
                product_type_id,
                selected_member_ids,
                bidding_round,
            ):
                continue
            renewed_subscription = cls.apply_auto_renewed_contract(
                bidding_round,
                subscription,
                actor,
                cache,
                round_prices_to_half_euro=round_prices_to_half_euro,
            )
            if renewed_subscription is None:
                continue
            created.append(renewed_subscription)
            if handled_member_ids is not None:
                handled_member_ids.add(subscription.member_id)
        return created

    @classmethod
    def _build_auto_renewal_context(cls, bidding_round, member_ids, cache):
        bid_member_ids = set(bidding_round.bids.values_list("member_id", flat=True))
        product_type_id = bidding_round.product_type_id
        renewing_subscriptions = (
            AutomaticSubscriptionRenewalService.get_subscriptions_that_will_be_renewed(
                reference_date=bidding_round.growing_period.start_date,
                cache=cache,
            )
        )
        selected_member_ids = (
            {str(member_id) for member_id in member_ids}
            if member_ids is not None
            else None
        )
        return (
            bid_member_ids,
            product_type_id,
            selected_member_ids,
            renewing_subscriptions,
        )

    @classmethod
    def _should_renew_subscription(
        cls,
        subscription,
        bid_member_ids,
        product_type_id,
        selected_member_ids,
        bidding_round,
    ) -> bool:
        if subscription.member_id in bid_member_ids:
            return False
        if subscription.product.type_id != product_type_id:
            return False
        if (
            selected_member_ids is not None
            and subscription.member_id not in selected_member_ids
        ):
            return False
        return not Subscription.objects.filter(
            member_id=subscription.member_id,
            period=bidding_round.growing_period,
            product_id=subscription.product_id,
            cancellation_ts__isnull=True,
        ).exists()

    @classmethod
    def apply_bid_contracts(
        cls, bidding_round, bid, position, actor, cache, round_prices_to_half_euro=True
    ):
        if MemberResetService.member_handled(bidding_round, bid.member):
            return []

        new_subscriptions = cls._materialize_bid_subscriptions(
            bid,
            bidding_round,
            position,
            actor,
            cache,
            round_prices_to_half_euro=round_prices_to_half_euro,
        )
        change = SolidarityContributionChange()
        cls._assign_solidarity_contribution(
            bid,
            new_subscriptions,
            bidding_round.growing_period,
            actor,
            cache,
            position,
            round_prices_to_half_euro=round_prices_to_half_euro,
            change=change,
        )
        if change.created_contribution is not None:
            cls._record_soli_change(bidding_round, bid.member, change)
        return new_subscriptions

    @classmethod
    def apply_auto_renewed_contract(
        cls,
        bidding_round,
        previous_subscription,
        actor,
        cache,
        round_prices_to_half_euro=True,
    ):
        member = previous_subscription.member
        if MemberResetService.member_handled(bidding_round, member):
            return None

        renewed_subscription = (
            AutomaticSubscriptionRenewalService.build_renewed_subscription(
                previous_subscription, cache=cache
            )
        )
        if renewed_subscription.period_id != bidding_round.growing_period_id:
            return None

        renewed_subscription.price_mode = (
            Subscription.PriceMode.BIDDING_ROUND_AUTO_RENEWED
        )
        renewed_subscription.save()
        BiddingRoundCreatedSubscription.objects.create(
            round=bidding_round,
            subscription=renewed_subscription,
            is_bidder_contract=False,
            monthly_price_per_share=cls._get_auto_renewed_price_per_share(
                bidding_round,
                renewed_subscription,
                cache,
                round_prices_to_half_euro=round_prices_to_half_euro,
            ),
        )
        change = SolidarityContributionChange()
        NonBidderContributionService.apply_floor_to_member(
            member=member,
            bidding_round=bidding_round,
            actor=actor,
            cache=cache,
            product_type_id=bidding_round.product_type_id,
            bid_member_ids=set(bidding_round.bids.values_list("member_id", flat=True)),
            round_prices_to_half_euro=round_prices_to_half_euro,
            change=change,
        )
        if change.created_contribution is not None:
            cls._record_soli_change(bidding_round, member, change)
        return renewed_subscription

    @classmethod
    def _get_auto_renewed_price_per_share(
        cls,
        bidding_round: BiddingRound,
        subscription: Subscription,
        cache: dict,
        round_prices_to_half_euro: bool = True,
    ) -> Decimal:
        """The round price for a member who did not bid.

        Non-bidders pay at least the round's reference value; if the bidders' rate is
        higher, it wins. A subscription that keeps its own price (custom or free) is
        frozen at that price instead. The per-share amount is scaled to the product's
        share size and frozen on the link, so later round changes cannot move the
        contract's price.
        """
        if BiddingRoundSubscriptionPriceService.has_individual_price(subscription):
            return (subscription.price_override / subscription.quantity).quantize(
                Decimal("0.0001")
            )
        product = subscription.product
        reference_value = BiddingRoundReferenceValueService.get_reference_value(
            bidding_round, product, cache
        )
        rate = BiddingRoundStatsService.build_non_bidder_rate_per_share(
            bidding_round, cache
        )
        if reference_value is not None:
            rate = max(reference_value, rate)
        size = BiddingRoundStatsService.get_product_size(product, bidding_round, cache)
        price = (rate * size).quantize(Decimal("0.01"))
        if round_prices_to_half_euro:
            price = PriceRoundingService.round_up_to_half_euro(price)
        return price.quantize(Decimal("0.0001"))

    @classmethod
    def apply_non_bidder_floor(
        cls, bidding_round, member, actor, cache, round_prices_to_half_euro=False
    ) -> bool:
        if MemberResetService.member_handled(bidding_round, member):
            return False

        change = SolidarityContributionChange()
        NonBidderContributionService.apply_floor_to_member(
            member=member,
            bidding_round=bidding_round,
            actor=actor,
            cache=cache,
            product_type_id=bidding_round.product_type_id,
            bid_member_ids=set(bidding_round.bids.values_list("member_id", flat=True)),
            round_prices_to_half_euro=round_prices_to_half_euro,
            change=change,
        )
        if change.created_contribution is not None:
            cls._record_soli_change(bidding_round, member, change)
            return True
        return False

    @classmethod
    def _materialize_bid_subscriptions(
        cls,
        bid: Bid,
        bidding_round: BiddingRound,
        position: Decimal | float | None,
        actor: TapirUser | None,
        cache: dict,
        round_prices_to_half_euro: bool = True,
    ) -> list[Subscription]:
        period = bidding_round.growing_period
        cls._replace_other_share_sizes(bid, bidding_round, actor, cache)

        subscription = cls._get_existing_subscription(bid.member, bid.product, period)
        if subscription is None:
            subscription = cls._build_subscription(bid, period, cache)
            subscription.save()
        else:
            subscription.quantity = bid.quantity
            subscription.price_override = None
            subscription.price_mode = Subscription.PriceMode.BIDDING_ROUND_BID
            subscription.save(
                update_fields=[
                    "quantity",
                    "price_override",
                    "price_mode",
                    "updated_at",
                ]
            )

        BiddingRoundCreatedSubscription.objects.create(
            round=bidding_round,
            subscription=subscription,
            is_bidder_contract=True,
            monthly_price_per_share=cls._get_price_per_share(
                bid,
                bidding_round,
                cache,
                position,
                round_prices_to_half_euro=round_prices_to_half_euro,
            ),
        )
        return [subscription]

    @classmethod
    def _replace_other_share_sizes(
        cls, bid: Bid, bidding_round: BiddingRound, actor: TapirUser | None, cache: dict
    ) -> None:
        """Replaces the member's contracts of other share sizes in the round's period.

        The auto-renewal can create a contract for the coming season before the round
        creates anything, so a bid on another size would otherwise result in two
        contracts: the old one keeps its own price and only the new one is priced from
        the round. A contract that already started is not replaced; the bid is
        reported as an error instead.
        """
        conflicting = Subscription.objects.filter(
            member=bid.member,
            period=bidding_round.growing_period,
            product__type_id=bidding_round.product_type_id,
            cancellation_ts__isnull=True,
        ).exclude(product_id=bid.product_id)
        if conflicting.filter(start_date__lte=get_today(cache=cache)).exists():
            raise ValidationError(
                _(
                    "Für dieses Mitglied läuft in dieser Periode bereits ein Vertrag einer anderen Anteilsgröße. Der Wechsel muss manuell geklärt werden."
                )
            )
        cancel_or_delete_subscriptions(
            member=bid.member,
            start_date=bidding_round.growing_period.start_date,
            product_type=bidding_round.product_type,
            actor=actor,
            exclude_product_id=bid.product_id,
            cache=cache,
        )

    @classmethod
    def _get_price_per_share(
        cls,
        bid: Bid,
        bidding_round: BiddingRound,
        cache: dict,
        position,
        round_prices_to_half_euro: bool = True,
    ) -> Decimal:
        """The round's average bid per share, scaled to the bid's share size.

        Freezing it on the link makes the contract's price independent of later
        changes to the round or to ``ProductPrice``.
        """
        average_per_share = (
            BiddingRoundStatsService.get_bidder_average_per_share_per_month(
                bidding_round, position, cache=cache
            )
        )
        size = BiddingRoundStatsService.get_product_size(
            bid.product, bidding_round, cache
        )
        price = (average_per_share * size).quantize(Decimal("0.01"))
        if round_prices_to_half_euro:
            price = PriceRoundingService.round_up_to_half_euro(price)
        return price.quantize(Decimal("0.0001"))

    @classmethod
    def _get_existing_subscription(
        cls, member: Member, product: Product, period: GrowingPeriod
    ) -> Subscription | None:
        """Contract creation never deletes anything: a subscription that already
        exists for the same member, product and season is reused and only its
        quantity is adjusted to the bid."""
        return (
            Subscription.objects.filter(
                member=member,
                period=period,
                product=product,
                cancellation_ts__isnull=True,
            )
            .order_by("created_at")
            .first()
        )

    @classmethod
    def _build_subscription(
        cls, bid: Bid, period: GrowingPeriod, cache: dict
    ) -> Subscription:
        now = get_now(cache=cache)
        return Subscription(
            member=bid.member,
            product=bid.product,
            period=period,
            quantity=bid.quantity,
            start_date=period.start_date,
            end_date=period.end_date,
            mandate_ref=MandateReferenceProvider.get_or_create_mandate_reference(
                member=bid.member, cache=cache
            ),
            consent_ts=now,
            withdrawal_consent_ts=now,
            auto_confirmed=now,
            price_override=None,
            price_mode=Subscription.PriceMode.BIDDING_ROUND_BID,
            notice_period_duration=NoticePeriodManager.get_notice_period_duration(
                product_type=bid.product.type,
                growing_period=period,
                cache=cache,
            ),
            notice_period_unit=NoticePeriodManager.get_notice_period_unit(
                product_type=bid.product.type,
                growing_period=period,
                cache=cache,
            ),
        )

    @classmethod
    def _assign_solidarity_contribution(
        cls,
        bid: Bid,
        new_subscriptions: list[Subscription],
        period: GrowingPeriod,
        actor: TapirUser | None,
        cache: dict,
        position,
        round_prices_to_half_euro: bool = True,
        change: SolidarityContributionChange | None = None,
    ) -> None:
        contract_monthly_total = sum(
            (
                SubscriptionPriceCalculator.get_monthly_price(
                    subscription, reference_date=period.start_date, cache=cache
                )
                for subscription in new_subscriptions
            ),
            Decimal("0"),
        )
        bid_monthly_total = (
            BiddingRoundStatsService.get_effective_amount(bid, position) * bid.quantity
        )
        contribution = bid_monthly_total - contract_monthly_total
        if round_prices_to_half_euro and contribution > 0:
            contribution = PriceRoundingService.round_up_to_half_euro(contribution)
        MemberSolidarityContributionService.assign_contribution_to_member(
            member=bid.member,
            change_date=period.start_date,
            amount=contribution,
            admin_confirmed=get_now(cache=cache),
            cache=cache,
            actor=actor,
            change=change,
        )

    @classmethod
    def _record_soli_change(
        cls,
        bidding_round: BiddingRound,
        member: Member,
        change: SolidarityContributionChange,
    ) -> None:
        BiddingRoundMemberSoliChange.objects.create(
            round=bidding_round,
            member=member,
            previous_contribution=change.previous_contribution,
            previous_end_date=change.previous_end_date,
            previous_cancellation_ts=change.previous_cancellation_ts,
            created_contribution=change.created_contribution,
        )
