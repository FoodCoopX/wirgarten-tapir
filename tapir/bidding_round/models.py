from decimal import Decimal

from django.db import models
from django.utils import timezone

from tapir.bidding_round.config import (
    BIDDING_ROUND_PROCEDURE_BID_RANGE,
    BIDDING_ROUND_PROCEDURE_SIMPLE,
    BIDDING_ROUND_STATUS_CONFIGURATION,
    OPTIONS_BIDDING_ROUND_PROCEDURE,
    OPTIONS_BIDDING_ROUND_STATUS,
)
from tapir.core.models import TapirModel
from tapir.log.models import LogEntry
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.wirgarten.models import (
    GrowingPeriod,
    Member,
    Product,
    ProductType,
    Subscription,
)


class BiddingRound(TapirModel):
    """One bidding round for a growing period.

    ``bidding_procedure`` selects how many amounts a member submits per share:
    ``BIDDING_ROUND_PROCEDURE_SIMPLE`` uses one to three amounts (``bid_levels``
    1-3), ``BIDDING_ROUND_PROCEDURE_BID_RANGE`` uses exactly two amounts
    (green/wish and red/pain threshold) and therefore requires ``bid_levels == 2``.
    The check constraints enforce both rules. ``contracts_created_at`` marks the
    round as evaluated: from then on the round is read-only.

    The ``locked_*`` fields freeze the evaluation base at ``average_bid_locked_at``,
    so contract creation uses exactly what the admin saw. Unlocking is only allowed
    while no contracts have been created.
    ``locked_bidder_average_factor`` is the solidarity factor
    ``Σ bids ÷ Σ catalog reference values`` the round applies to the product
    prices; amounts are derived as ``reference value × factor``, so the factor is
    stored as-is. ``locked_bid_range_position`` is the position (0-100) on the
    bidder distribution. ``locked_average_bid_rounding`` is the step (0 = none)
    every derived price is rounded up to. ``locked_surcharge_percent`` together
    with ``locked_surcharge_on_bids``/``locked_surcharge_on_average`` records how
    the surcharge was applied.

    ``update_existing_contracts`` is the admin's explicit confirmation that creating
    contracts from this round may overwrite existing and auto-renewed contracts. The
    round cannot be created or edited without it, and contract creation refuses
    without it.

    ``include_auto_renewed`` is an evaluation/projection switch. It is no longer
    part of the round form, and contract creation always includes auto-renewed
    contracts.
    """

    growing_period = models.ForeignKey(GrowingPeriod, on_delete=models.CASCADE)
    name = models.CharField(max_length=200)
    status = models.CharField(
        max_length=20,
        choices=OPTIONS_BIDDING_ROUND_STATUS,
        default=BIDDING_ROUND_STATUS_CONFIGURATION,
    )
    product_type = models.ForeignKey(ProductType, on_delete=models.CASCADE)
    target_amount_per_year = models.DecimalField(
        max_digits=12, decimal_places=2, null=True
    )
    bidding_procedure = models.CharField(
        max_length=20,
        choices=OPTIONS_BIDDING_ROUND_PROCEDURE,
        default=BIDDING_ROUND_PROCEDURE_SIMPLE,
    )
    bid_levels = models.PositiveSmallIntegerField(default=1)
    include_auto_renewed = models.BooleanField(default=True)
    update_existing_contracts = models.BooleanField(default=False)
    # Frozen evaluation values, so contract creation uses exactly what the admin
    # saw. Unlocking is only allowed while no contracts have been created.
    average_bid_locked_at = models.DateTimeField(null=True)
    locked_bid_range_position = models.DecimalField(
        max_digits=5, decimal_places=2, null=True
    )
    locked_bidder_average_factor = models.DecimalField(
        max_digits=8, decimal_places=4, null=True
    )
    locked_average_bid_rounding = models.DecimalField(
        max_digits=5, decimal_places=2, default=0
    )
    locked_surcharge_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=0
    )
    locked_surcharge_on_bids = models.BooleanField(default=False)
    locked_surcharge_on_average = models.BooleanField(default=False)
    start_at = models.DateTimeField(default=timezone.now)
    end_at = models.DateTimeField()
    contracts_created_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(bid_levels__gte=1) & models.Q(bid_levels__lte=3),
                name="bidding_round_bid_levels_between_1_and_3",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE)
                    | models.Q(bid_levels=2)
                ),
                name="bidding_round_bid_range_requires_two_levels",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"


class BiddingRoundProductPrice(TapirModel):
    """Reference value and minimum amount per share of one product, plus its size.

    ``reference_value`` is the catalog price of the growing period
    (``ProductPrice.price``) and therefore the monthly amount of one share of this
    product. The round derives contract prices from it by multiplying with the
    round's solidarity factor; after the average bid is locked the stored value is
    used. ``min_amount`` is the freely maintained monthly minimum for one share and
    may not exceed ``reference_value``. ``size`` is the share size from
    ``ProductPrice.size``; it only counts capacity, never prices.
    """

    round = models.ForeignKey(
        BiddingRound, on_delete=models.CASCADE, related_name="prices"
    )
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    reference_value = models.DecimalField(max_digits=8, decimal_places=2, null=True)
    min_amount = models.DecimalField(max_digits=8, decimal_places=2, null=True)
    size = models.DecimalField(max_digits=8, decimal_places=4, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["round", "product"],
                name="uniq_bidding_round_product_price",
            )
        ]

    def __str__(self):
        return f"{self.round} - {self.product}"


class Bid(TapirModel):
    """One bid per member and round: a product, a number of shares and the amounts.

    ``amount_1`` to ``amount_3`` are the monthly amounts per share of the round's
    procedure; the bid range uses ``amount_1`` as green/wish and ``amount_2`` as
    red/pain threshold. ``entered_by_admin`` marks bids captured by an admin on
    behalf of the member. ``admin_confirmed`` is set when an admin confirms the bid;
    the timestamp is the confirmation gate for contract creation and is cleared when
    the bid amounts change. The pickup location is not stored on the bid: statistics
    and contract creation use the member's location at the growing period's start date
    (``MemberPickupLocationGetter``).
    """

    round = models.ForeignKey(
        BiddingRound, on_delete=models.CASCADE, related_name="bids"
    )
    member = models.ForeignKey(Member, on_delete=models.CASCADE)
    entered_by_admin = models.BooleanField(default=False)
    admin_confirmed = models.DateTimeField(null=True)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField(default=1)
    amount_1 = models.DecimalField(max_digits=8, decimal_places=2, null=True)
    amount_2 = models.DecimalField(max_digits=8, decimal_places=2, null=True)
    amount_3 = models.DecimalField(max_digits=8, decimal_places=2, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["round", "member"], name="uniq_bidding_round_member"
            ),
        ]

    def __str__(self):
        amount = self.amount_1 or self.amount_2 or self.amount_3 or Decimal("0")
        return (
            f"{self.round} - {self.member} ({self.product}, {self.quantity} x {amount})"
        )


class BiddingRoundCreatedSubscription(TapirModel):
    """Links a subscription created by a bidding round to that round, so the created
    contracts can be listed. A subscription can be linked once per round.

    ``monthly_price_per_share`` freezes the price the round gave the contract, so later
    changes to the round's results or to ``ProductPrice`` cannot move it.
    ``is_bidder_contract`` marks contracts created from a bid, as opposed to
    auto-renewed contracts.
    """

    round = models.ForeignKey(
        BiddingRound, on_delete=models.CASCADE, related_name="created_subscriptions"
    )
    subscription = models.ForeignKey(
        Subscription, on_delete=models.CASCADE, related_name="+"
    )
    monthly_price_per_share = models.DecimalField(
        max_digits=8, decimal_places=4, null=True
    )
    is_bidder_contract = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["round", "subscription"],
                name="uniq_bidding_round_created_subscription",
            )
        ]

    def __str__(self):
        return f"{self.round} - {self.subscription}"


class BiddingRoundMemberSoliChange(TapirModel):
    """Records that a round changed a member's solidarity contribution, so a member
    reset can revert it.

    A change is recorded only when the round actually wrote a contribution: a bidder
    whose contribution is created or a non-bidder whose floor raises the contribution.
    Together with :class:`BiddingRoundCreatedSubscription` it marks the round as
    having state applied for the member. ``previous_*`` holds what the round's
    mutation changed on the row before the new contribution, so the reset can restore
    it; the row may have been deleted in the meantime, in which case
    ``previous_contribution`` is ``None`` and only the ``previous_*`` values survive.
    """

    round = models.ForeignKey(
        BiddingRound, on_delete=models.CASCADE, related_name="soli_changes"
    )
    member = models.ForeignKey(Member, on_delete=models.CASCADE)
    previous_contribution = models.ForeignKey(
        SolidarityContribution,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    previous_end_date = models.DateField(null=True)
    previous_cancellation_ts = models.DateField(null=True)
    created_contribution = models.ForeignKey(
        SolidarityContribution,
        on_delete=models.CASCADE,
        related_name="+",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["round", "member"],
                name="uniq_bidding_round_member_soli_change",
            )
        ]

    def __str__(self):
        return f"{self.round} - {self.member}"


class BiddingRoundMemberResetLogEntry(LogEntry):
    template_name = "bidding_round/log/member_reset_log_entry.html"

    round_name = models.CharField(max_length=200)
    subscriptions_deleted = models.PositiveIntegerField(default=0)
    contribution_reverted = models.BooleanField(default=False)
    reason = models.TextField(blank=True)

    def populate(
        self,
        round_name=None,
        subscriptions_deleted=0,
        contribution_reverted=False,
        reason="",
        *args,
        **kwargs,
    ):
        self.round_name = round_name
        self.subscriptions_deleted = subscriptions_deleted
        self.contribution_reverted = contribution_reverted
        self.reason = reason
        return super().populate(*args, **kwargs)
