from collections import Counter, defaultdict

from tapir.bakery.models import (
    AvailableBreadsForDeliveryDay,
    BreadsPerPickupLocationPerWeek,
    BreadsToBakePerWeek,
)
from tapir.bakery.services.bread_choice_deadline_service import (
    BreadChoiceDeadlineService,
)
from tapir.bakery.services.bread_delivery_context_service import (
    BreadDeliveryContextService,
)
from tapir.pickup_locations.services.pickup_location_delivery_day_service import (
    PickupLocationDeliveryDayService,
)
from tapir.utils.shortcuts import get_from_cache_or_compute


class OutdatedPlanService:
    """Whether deliveries or direct orders changed since a day's plan was saved."""

    @classmethod
    def is_plan_outdated(
        cls, year: int, delivery_week: int, delivery_day: int, cache: dict
    ) -> bool:
        return bool(
            cls.get_outdated_pickup_location_ids(
                year, delivery_week, delivery_day, cache=cache
            )
        )

    @classmethod
    def get_outdated_pickup_location_ids(
        cls, year: int, delivery_week: int, delivery_day: int, cache: dict
    ) -> set[str]:
        """
        The day's pickup locations whose saved loaves no longer match their
        deliveries. Empty when no plan is saved for the day, and once the day
        is past: the plan is then a record and can't be calculated again.
        """
        return get_from_cache_or_compute(
            get_from_cache_or_compute(
                cache, "outdated_plan_pickup_location_ids", lambda: {}
            ),
            (year, delivery_week, delivery_day),
            lambda: cls._compute(year, delivery_week, delivery_day, cache),
        )

    @classmethod
    def _compute(
        cls, year: int, delivery_week: int, delivery_day: int, cache: dict
    ) -> set[str]:
        if BreadChoiceDeadlineService.is_delivery_day_past(
            year, delivery_week, delivery_day, cache=cache
        ):
            return set()

        day_location_ids = set(
            PickupLocationDeliveryDayService.get_pickup_location_ids_for_delivery_day(
                day=delivery_day, cache=cache
            )
        )
        shared_out = defaultdict(Counter)
        for row in BreadsPerPickupLocationPerWeek.objects.filter(
            year=year,
            delivery_week=delivery_week,
            pickup_location_id__in=day_location_ids,
        ):
            shared_out[row.pickup_location_id][row.bread_id] += row.count

        planned_deliveries = Counter()
        for row in BreadsToBakePerWeek.objects.filter(
            year=year, delivery_week=delivery_week, delivery_day=delivery_day
        ):
            planned_deliveries[row.bread_id] += row.quantity - row.remaining

        if not shared_out and not planned_deliveries:
            return set()

        deliveries_by_location = {
            location_id: deliveries
            for location_id, deliveries in (
                BreadDeliveryContextService.get_deliveries_by_location_for_week(
                    year=year, delivery_week=delivery_week, cache=cache
                ).items()
            )
            if location_id in day_location_ids
        }
        location_ids = shared_out.keys() | deliveries_by_location.keys()

        # The loaves per pickup location are saved without their day: when a
        # location moved to another day, they no longer add up to the day's plan.
        if planned_deliveries and +planned_deliveries != sum(
            shared_out.values(), Counter()
        ):
            return day_location_ids

        # A choice of a bread not baked that day is in no plan, however often
        # it is calculated.
        baked_bread_ids = set(planned_deliveries) | set(
            AvailableBreadsForDeliveryDay.objects.filter(
                year=year,
                delivery_week=delivery_week,
                delivery_day=delivery_day,
                bread__is_active=True,
            ).values_list("bread_id", flat=True)
        )
        return {
            location_id
            for location_id in location_ids
            if cls._do_deliveries_differ(
                shared_out.get(location_id, Counter()),
                deliveries_by_location.get(location_id, []),
                baked_bread_ids,
            )
        }

    @classmethod
    def _do_deliveries_differ(
        cls, loaves: Counter, deliveries: list, baked_bread_ids: set
    ) -> bool:
        ordered = Counter(
            delivery.bread_id
            for delivery in deliveries
            if delivery.bread_id in baked_bread_ids
        )
        return loaves.total() != len(deliveries) or not ordered <= loaves
