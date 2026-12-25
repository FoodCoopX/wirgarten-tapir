from django.db import transaction
from django.db.models import Q

from tapir.accounts.models import TapirUser
from tapir.bakery.models import (
    AvailableBreadsForDeliveryDay,
    Bread,
    BreadDelivery,
)
from tapir.bakery.services.bread_choice_clearing_service import (
    BreadChoiceClearingService,
)
from tapir.bakery.services.bread_choice_deadline_service import (
    BreadChoiceDeadlineService,
)
from tapir.bakery.services.bread_delivery_context_service import (
    BreadDeliveryContextService,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.utils import get_today


class BreadDeactivationService:
    """
    A deactivated bread is no longer baked, so the members' choices of it are
    cleared for every delivery day that is not over
    (BreadChoiceDeadlineService.is_delivery_day_over).
    """

    @classmethod
    def get_upcoming_choices(cls, bread: Bread, cache: dict) -> list[BreadDelivery]:
        current_year, current_week, _ = get_today(cache=cache).isocalendar()
        choices = BreadDelivery.objects.filter(
            Q(year__gt=current_year)
            | Q(year=current_year, delivery_week__gte=current_week),
            bread=bread,
        ).select_related("subscription")
        return [
            choice for choice in choices if not cls._is_delivered(choice, cache=cache)
        ]

    @classmethod
    def _is_delivered(cls, choice: BreadDelivery, cache: dict) -> bool:
        pickup_location_id = BreadDeliveryContextService.get_pickup_location_id(
            choice, cache=cache
        )
        delivery_day = TapirCache.get_delivery_day_by_pickup_location_id(
            cache=cache
        ).get(pickup_location_id)
        if delivery_day is None:
            return False
        return BreadChoiceDeadlineService.is_delivery_day_over(
            choice.year, choice.delivery_week, delivery_day, cache=cache
        )

    @classmethod
    def deactivate(cls, bread: Bread, actor: TapirUser | None, cache: dict) -> int:
        """
        Saves the bread as inactive and returns how many choices it cleared.

        A member choosing the bread at that moment holds the lock
        BreadChoiceService.check_direct_order_limit takes on its entries: the
        choice is either committed first, and cleared here, or finds the bread
        inactive. The choices are cleared after the commit, because clearing
        them under the lock could deadlock (see WeeklyPlanService).
        """
        with transaction.atomic():
            list(
                AvailableBreadsForDeliveryDay.objects.select_for_update()
                .filter(bread=bread)
                .order_by("id")
                .values_list("id", flat=True)
            )
            bread.is_active = False
            bread.save()

        return BreadChoiceClearingService.clear(
            cls.get_upcoming_choices(bread, cache=cache), actor=actor
        )
