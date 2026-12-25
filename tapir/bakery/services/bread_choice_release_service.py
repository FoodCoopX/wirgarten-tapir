from collections.abc import Collection
from datetime import date

from django.db import transaction

from tapir.bakery.models import BreadChoiceChangedLogEntry, BreadDelivery
from tapir.wirgarten.models import Member


class ReleasedBreadChoice:
    """
    A member's choice whose slot was removed. Called when the transaction is
    committed: logs the choice as lost, unless a new slot has taken it over.
    """

    def __init__(self, delivery: BreadDelivery):
        self.bread = delivery.bread
        self.member_id = delivery.subscription.member_id
        self.year = delivery.year
        self.delivery_week = delivery.delivery_week
        self.is_taken_over = False
        self.log_entry = BreadChoiceChangedLogEntry().populate_choice(
            delivery=delivery, old_bread=delivery.bread, new_bread=None, actor=None
        )

    def __call__(self):
        # Deleting a member deletes their contracts first.
        if not self.is_taken_over and Member.objects.filter(id=self.member_id).exists():
            self.log_entry.save()

    def fits(self, delivery: BreadDelivery) -> bool:
        return not self.is_taken_over and (
            self.member_id,
            self.year,
            self.delivery_week,
        ) == (
            delivery.subscription.member_id,
            delivery.year,
            delivery.delivery_week,
        )


class BreadChoiceReleaseService:
    """
    Moves bread choices from a contract to the one replacing it. The old
    contract is ended or deleted before the new one exists, so the choices wait
    among the transaction's on_commit callbacks, which a rollback discards.
    """

    @classmethod
    def release(cls, deliveries: Collection[BreadDelivery], today: date):
        """
        To be called before the slots are deleted. Past choices are left out:
        nothing changes for the member.
        """
        current_year, current_week, _ = today.isocalendar()
        for delivery in (
            BreadDelivery.objects.filter(
                id__in=[delivery.id for delivery in deliveries], bread__isnull=False
            )
            .select_related("bread", "subscription__member")
            .order_by("year", "delivery_week", "slot_number")
        ):
            if (delivery.year, delivery.delivery_week) >= (current_year, current_week):
                transaction.on_commit(ReleasedBreadChoice(delivery))

    @classmethod
    def take_over(cls, new_deliveries: Collection[BreadDelivery]):
        """Sets the breads of slots not saved yet from this transaction's released choices."""
        released = [
            callback
            for _, callback, *_ in transaction.get_connection().run_on_commit
            if isinstance(callback, ReleasedBreadChoice)
        ]
        if not released:
            return
        for delivery in new_deliveries:
            choice = next((c for c in released if c.fits(delivery)), None)
            if choice is not None:
                delivery.bread = choice.bread
                choice.is_taken_over = True
