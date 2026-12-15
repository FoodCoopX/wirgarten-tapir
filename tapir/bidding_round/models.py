from django.db import models
from django.utils import timezone

from tapir.bidding_round.config import (
    BIDDING_ROUND_STATUS_CONFIGURATION,
    OPTIONS_BIDDING_ROUND_STATUS,
)
from tapir.core.models import TapirModel
from tapir.wirgarten.models import (
    GrowingPeriod,
    Member,
    Product,
    ProductType,
    Subscription,
)


class BiddingRound(TapirModel):
    """One bidding round for a growing period.

    The round carries the single biddable product type and its target amount per
    year. Members submit one bid for one product of that type. ``contracts_created_at``
    marks the round as evaluated: from then on the round is read-only.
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
    start_at = models.DateTimeField(default=timezone.now)
    end_at = models.DateTimeField()
    contracts_created_at = models.DateTimeField(null=True)
    comment = models.TextField(blank=True)

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"


class BiddingRoundProductPrice(TapirModel):
    """Reference value per base share and minimum amount per share size, plus the size.

    ``reference_value`` is derived from ``ProductPrice.price / ProductPrice.size``
    of the growing period until it is frozen; after that the stored value is used.
    ``min_amount`` is the freely maintained monthly minimum for one share of this
    size; it may not exceed ``reference_value × size``. ``size`` is the round's size
    for the product and comes from ``ProductPrice.size``; it turns the round's
    average bid into an amount per product share and back.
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
    """One bid per member and round: a product, a number of shares and an amount.

    ``amount_1`` is the monthly amount per share. The pickup location is not stored on
    the bid: statistics and contract creation use the member's location at the growing
    period's start date (``MemberPickupLocationGetter``).
    """

    round = models.ForeignKey(
        BiddingRound, on_delete=models.CASCADE, related_name="bids"
    )
    member = models.ForeignKey(Member, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField(default=1)
    amount_1 = models.DecimalField(max_digits=8, decimal_places=2, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["round", "member"], name="uniq_bidding_round_member"
            ),
        ]

    def __str__(self):
        return f"{self.round} - {self.member} ({self.product})"


class BiddingRoundCreatedSubscription(TapirModel):
    """Links a subscription created by a bidding round to that round, so the created
    contracts can be listed. A subscription can be linked once per round.

    ``monthly_price_per_share`` freezes the price the round gave the contract, so later
    changes to the round's results or to ``ProductPrice`` cannot move it.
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

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["round", "subscription"],
                name="uniq_bidding_round_created_subscription",
            )
        ]

    def __str__(self):
        return f"{self.round} - {self.subscription}"
