from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from tapir.core.models import TapirModel
from tapir.log.models import LogEntry
from tapir.wirgarten.models import (
    Member,
    PickupLocation,
    Subscription,
)


class BreadLabel(TapirModel):
    is_active = models.BooleanField(default=True)
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class BreadGroup(TapirModel):
    """
    Breads made from one dough. On a baking day the solver lets them share a
    stove layer, and every grouped bread's min_pieces and max_pieces bound the
    group's total instead of the bread alone.
    """

    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Bread(TapirModel):
    name = models.CharField(max_length=200, unique=True)
    group = models.ForeignKey(
        "BreadGroup",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="breads",
    )
    picture = models.ImageField(
        upload_to="breads/",
        blank=True,
        null=True,
        help_text="Image from media library with link",
    )
    description = models.TextField(
        blank=True, help_text="Description text for the bread"
    )
    ingredients_text = models.TextField(
        blank=True,
        help_text="Free-text ingredient list, shown in the bread mail tokens",
    )
    weight = models.FloatField(
        validators=[MinValueValidator(0)],
        help_text="Weight in grams",
    )
    labels = models.ManyToManyField("BreadLabel", related_name="breads", blank=True)
    pieces_per_stove_layer = models.JSONField(
        blank=True,
        null=True,
        default=list,
        help_text="List of possible pieces per stove layer (e.g., [10, 11, 12] or [22, 24])",
    )
    one_batch_can_be_baked_in_more_than_one_stove = models.BooleanField(
        default=False
    )  # this because the dough can be put in the fridge
    min_pieces = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="Minimum number of pieces that should be baked for this bread on a baking day (e.g., to ensure that there are enough pieces for walk-in customers)",
    )
    max_pieces = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="Maximum number of pieces that should be baked for this bread on a baking day (e.g., to limit the amount of bread that can be ordered for this bread)",
    )
    min_remaining_pieces = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="Minimum amount of breads that should remain available for this bread on a baking day (e.g., for walk-in customers)",
    )
    max_direct_order_percent = models.PositiveSmallIntegerField(
        default=100,
        validators=[MaxValueValidator(100)],
        help_text="Share of a baking day's capacity (max_pieces, less min_remaining_pieces) that members may order directly, in percent. See DirectOrderLimitService.",
    )

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Ingredient(TapirModel):
    is_active = models.BooleanField(default=True)
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    is_organic = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class BreadContent(TapirModel):
    bread = models.ForeignKey(
        "Bread", on_delete=models.CASCADE, related_name="contents"
    )
    ingredient = models.ForeignKey(
        "Ingredient",
        on_delete=models.PROTECT,
        related_name="bread_uses",
    )
    amount = models.FloatField(
        validators=[MinValueValidator(0)],
        help_text="Amount in grams or percentage",
    )
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("bread", "ingredient")
        ordering = ["sort_order"]

    def __str__(self):
        return f"{self.bread.name} - {self.ingredient.name}"


class BreadCapacityPickupLocation(TapirModel):
    """
    No longer read nor written: a bread is offered at every pickup location of
    the days it is baked on, and DirectOrderLimitService limits direct orders
    per bread and day. Kept until a follow-up migration drops it.
    """

    year = models.PositiveIntegerField(help_text="Year for which this capacity applies")
    delivery_week = models.PositiveIntegerField(help_text="Delivery week number (1-53)")
    pickup_location = models.ForeignKey(
        PickupLocation,
        on_delete=models.CASCADE,
        blank=False,
        null=False,
        related_name="bread_capacities",
    )
    bread = models.ForeignKey(
        "Bread",
        on_delete=models.CASCADE,
        related_name="capacity_entries",
    )
    capacity = models.PositiveIntegerField(
        validators=[MinValueValidator(0)],
        help_text="Maximum number of breads of this type that can be delivered to this pickup location on this delivery day",
    )

    class Meta:
        unique_together = ("pickup_location", "year", "delivery_week", "bread")
        indexes = [
            models.Index(fields=["year", "delivery_week"]),
        ]

    def __str__(self):
        return f"{self.bread.name} @ {self.pickup_location} {self.capacity} (Week {self.delivery_week}/{self.year})"


class AvailableBreadsForDeliveryDay(TapirModel):
    year = models.PositiveIntegerField()
    delivery_week = models.PositiveIntegerField()
    delivery_day = models.PositiveIntegerField(
        help_text="Day of week for delivery (0=Monday, 6=Sunday)"
    )
    bread = models.ForeignKey(
        "Bread", on_delete=models.CASCADE, related_name="delivery_days"
    )

    class Meta:
        unique_together = ("year", "delivery_week", "delivery_day", "bread")

    def __str__(self):
        return f"{self.bread.name} - Day {self.delivery_day} (Week {self.delivery_week}/{self.year})"


class BreadDelivery(TapirModel):
    year = models.PositiveIntegerField()
    delivery_week = models.PositiveIntegerField()
    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.CASCADE,
    )
    slot_number = models.PositiveIntegerField(
        default=1
    )  # 1, 2, 3, ... up to subscription.quantity
    bread = models.ForeignKey(
        Bread,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["year", "delivery_week", "slot_number"]
        unique_together = ("subscription", "year", "delivery_week", "slot_number")
        indexes = [
            models.Index(fields=["year", "delivery_week", "bread"]),
        ]

    def __str__(self):
        return f"Delivery {self.subscription} - Week {self.delivery_week}/{self.year} #{self.slot_number}"


class PreferredBread(TapirModel):
    member = models.OneToOneField(
        Member, on_delete=models.CASCADE, related_name="preferred_breads"
    )
    breads = models.ManyToManyField("Bread", related_name="preferred_by_members")

    def __str__(self):
        return f"Preferred breads for {self.member}"


class BreadsPerPickupLocationPerWeek(TapirModel):
    year = models.PositiveIntegerField()
    delivery_week = models.PositiveIntegerField()
    pickup_location = models.ForeignKey(
        PickupLocation,
        on_delete=models.CASCADE,
        related_name="bread_counts",
    )
    bread = models.ForeignKey(
        "Bread",
        on_delete=models.CASCADE,
        related_name="pickup_location_counts",
    )
    count = models.PositiveIntegerField(default=0)

    class Meta:
        # As on BreadCapacityPickupLocation: the unique constraint indexes
        # everything that starts with the station, and the query that reads
        # this table is "the whole week".
        indexes = [
            models.Index(fields=["year", "delivery_week"]),
        ]
        unique_together = ["pickup_location", "year", "delivery_week", "bread"]

    def __str__(self):
        return f"{self.bread.name} @ {self.pickup_location} (Week {self.delivery_week}/{self.year}): {self.count}"


class BreadsToBakePerWeek(TapirModel):
    """
    A bread with fixed_pieces occupies no stove layers (unless it shares them
    with its BreadGroup), so its quantity cannot be recovered by summing
    StoveSession.
    """

    year = models.PositiveIntegerField()
    delivery_week = models.PositiveIntegerField()
    # Null for a whole-week plan, set for a plan made day by day.
    delivery_day = models.PositiveIntegerField(null=True, blank=True)
    bread = models.ForeignKey(
        "Bread", on_delete=models.CASCADE, related_name="quantities_to_bake"
    )
    quantity = models.PositiveIntegerField(help_text="Total pieces to bake")
    remaining = models.PositiveIntegerField(
        default=0, help_text="Pieces beyond what the deliveries need"
    )

    class Meta:
        unique_together = ("year", "delivery_week", "delivery_day", "bread")
        indexes = [models.Index(fields=["year", "delivery_week", "delivery_day"])]
        constraints = [
            # unique_together does not cover the whole-week rows: NULL never
            # equals NULL, so the constraint above admits any number of them.
            models.UniqueConstraint(
                fields=["year", "delivery_week", "bread"],
                condition=models.Q(delivery_day__isnull=True),
                name="unique_breads_to_bake_per_whole_week",
            )
        ]

    def __str__(self):
        return f"{self.bread.name}: {self.quantity} (Week {self.delivery_week}/{self.year})"


class StoveSession(TapirModel):
    """
    One row per bread and layer: breads of one BreadGroup can share a layer,
    which then has a row for each of them.
    """

    year = models.PositiveIntegerField()
    delivery_week = models.PositiveIntegerField()
    # Null for a whole-week plan, set for a plan made day by day.
    delivery_day = models.PositiveIntegerField(null=True, blank=True)
    session_number = models.PositiveIntegerField()
    layer_number = models.PositiveIntegerField()
    bread = models.ForeignKey(
        "Bread",
        on_delete=models.CASCADE,
        null=True,  # Null if layer is empty
        related_name="stove_sessions",
    )
    quantity = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["session_number", "layer_number"]
        unique_together = [
            "year",
            "delivery_week",
            "delivery_day",
            "session_number",
            "layer_number",
            "bread",
        ]
        constraints = [
            # unique_together does not cover the whole-week rows: NULL never
            # equals NULL, so the constraint above admits any number of them.
            # For the same reason neither constraint stops several empty
            # (bread NULL) rows on one layer; save_solution_to_db writes none.
            models.UniqueConstraint(
                fields=[
                    "year",
                    "delivery_week",
                    "session_number",
                    "layer_number",
                    "bread",
                ],
                condition=models.Q(delivery_day__isnull=True),
                name="unique_stove_session_per_whole_week",
            )
        ]

    def __str__(self):
        bread_name = self.bread.name if self.bread else "Empty"
        return f"Session {self.session_number} Layer {self.layer_number} - {bread_name}"


class PreferenceSatisfactionLogging(TapirModel):
    year = models.PositiveIntegerField()
    delivery_week = models.PositiveIntegerField()
    delivery_day = models.PositiveIntegerField()
    pickup_location = models.ForeignKey(
        PickupLocation,
        on_delete=models.CASCADE,
        related_name="preference_satisfaction_logs",
    )
    percentage_satisfied = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        help_text="Percentage of deliveries that matched at least one preferred bread label",
    )

    class Meta:
        unique_together = ["year", "delivery_week", "delivery_day", "pickup_location"]

    def __str__(self):
        return f"Satisfaction {self.pickup_location} Day {self.delivery_day} (Week {self.delivery_week}/{self.year}): {self.percentage_satisfied}%"


# this model is only filled in case there are overrides to the defaults in the bread model
# or if fixed_pieces or max_pieces need to be given for a specific delivery day
class BreadSpecificsPerDeliveryDay(TapirModel):
    year = models.PositiveIntegerField()
    delivery_week = models.PositiveIntegerField()
    delivery_day = models.PositiveIntegerField()
    bread = models.ForeignKey(
        "Bread",
        on_delete=models.CASCADE,
        related_name="specifics_per_delivery_day",
    )
    min_pieces = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="Minimum number of pieces that should be baked for this bread on this delivery day (e.g., to ensure that there are enough pieces for walk-in customers)",
    )
    max_pieces = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="Maximum number of pieces that should be baked for this bread on this delivery day (e.g., to limit the amount of bread that can be ordered for this bread)",
    )
    min_remaining_pieces = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="Minimum amount of breads that should remain available for this bread on this delivery day (e.g., for walk-in customers)",
    )
    fixed_pieces = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="If set, exactly this number of pieces should be baked for this bread on this delivery day (overrides min/max)",
    )
    max_direct_order_percent = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        validators=[MaxValueValidator(100)],
        help_text="Overrides the bread's max_direct_order_percent on this delivery day",
    )

    class Meta:
        indexes = [
            models.Index(fields=["year", "delivery_week", "delivery_day"]),
        ]
        unique_together = ["year", "delivery_week", "delivery_day", "bread"]

    def __str__(self):
        return f"{self.bread.name} specifics for Day {self.delivery_day} (Week {self.delivery_week}/{self.year})"


class BreadChoiceChangedLogEntry(LogEntry):
    template_name = "bakery/log/bread_choice_changed_log_entry.html"

    year = models.PositiveIntegerField()
    delivery_week = models.PositiveIntegerField()
    # Names, so that the entry outlives the breads. Empty without a choice.
    old_bread_name = models.CharField(max_length=200, blank=True)
    new_bread_name = models.CharField(max_length=200, blank=True)

    def populate_choice(
        self,
        delivery: BreadDelivery,
        old_bread: Bread | None,
        new_bread: Bread | None,
        actor,
    ):
        self.populate(actor=actor, user=delivery.subscription.member)
        self.year = delivery.year
        self.delivery_week = delivery.delivery_week
        self.old_bread_name = old_bread.name if old_bread else ""
        self.new_bread_name = new_bread.name if new_bread else ""
        return self


class PreferredBreadsChangedLogEntry(LogEntry):
    template_name = "bakery/log/preferred_breads_changed_log_entry.html"

    # Comma-separated names, so that the entry outlives the breads.
    old_bread_names = models.TextField(blank=True)
    new_bread_names = models.TextField(blank=True)

    def populate_breads(self, old_breads, new_breads, actor, user):
        self.populate(actor=actor, user=user)
        self.old_bread_names = self._join_names(old_breads)
        self.new_bread_names = self._join_names(new_breads)
        return self

    @staticmethod
    def _join_names(breads) -> str:
        return ", ".join(sorted(bread.name for bread in breads))
