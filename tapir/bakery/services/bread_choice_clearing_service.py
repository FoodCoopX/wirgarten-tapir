from collections.abc import Collection

from django.db import transaction

from tapir.accounts.models import TapirUser
from tapir.bakery.models import BreadChoiceChangedLogEntry, BreadDelivery


class BreadChoiceClearingService:
    """Takes back members' bread choices that can no longer be supplied."""

    @classmethod
    @transaction.atomic
    def clear(
        cls, deliveries: Collection[BreadDelivery], actor: TapirUser | None
    ) -> int:
        """
        Returns how many choices it cleared. The breads are checked again under
        lock: a member who switched to another bread since the deliveries were
        read keeps that choice.
        """
        bread_id_when_read = {delivery.id: delivery.bread_id for delivery in deliveries}
        to_clear = [
            delivery
            for delivery in BreadDelivery.objects.select_for_update(of=("self",))
            .filter(id__in=bread_id_when_read, bread__isnull=False)
            .select_related("bread", "subscription__member")
            .order_by("id")
            if delivery.bread_id == bread_id_when_read[delivery.id]
        ]
        for delivery in to_clear:
            BreadChoiceChangedLogEntry().populate_choice(
                delivery=delivery,
                old_bread=delivery.bread,
                new_bread=None,
                actor=actor,
            ).save()
        BreadDelivery.objects.filter(
            id__in=[delivery.id for delivery in to_clear]
        ).update(bread=None)
        return len(to_clear)
