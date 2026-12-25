from collections import Counter, defaultdict

from tapir.bakery.models import (
    Bread,
    BreadsPerPickupLocationPerWeek,
    PreferenceSatisfactionLogging,
    PreferredBread,
)
from tapir.bakery.services.bread_delivery_context_service import (
    BreadDeliveryContextService,
)
from tapir.utils.services.tapir_cache import TapirCache


class PreferenceSatisfactionService:
    """
    How many members get a bread they want from a distribution.

    The direct orders are served first. The remaining loaves go to the open
    slots so that as many as possible get one of their member's favourites,
    the rule the solver plans by (C14 in solver_model). An open slot without
    favourites counts as satisfied.
    """

    @classmethod
    def get_metrics(
        cls,
        year: int,
        delivery_week: int,
        delivery_day: int | None,
        cache: dict,
        distribution: dict[tuple[str, str], int] | None = None,
    ) -> dict:
        """
        distribution: the loaves by (bread id, pickup location id) of a plan not
        saved yet; None for the saved one. Days without a plan are left out.
        """
        deliveries_by_location = (
            BreadDeliveryContextService.get_deliveries_by_location_for_week(
                year=year,
                delivery_week=delivery_week,
                cache=cache,
                delivery_day=delivery_day,
            )
        )
        if distribution is None:
            distribution = cls._get_saved_distribution(year, delivery_week)

        delivery_days = TapirCache.get_delivery_day_by_pickup_location_id(cache=cache)
        planned_days = {
            delivery_days.get(location_id) for _, location_id in distribution
        }
        deliveries_by_location = {
            location_id: deliveries
            for location_id, deliveries in deliveries_by_location.items()
            if delivery_days.get(location_id) in planned_days
        }
        if not deliveries_by_location:
            return {"locations": []}

        deliveries = [d for ds in deliveries_by_location.values() for d in ds]
        # .all() reads the prefetch cache; any other method queries per member.
        favourites_by_member_id = {
            preferred.member_id: list(preferred.breads.all())
            for preferred in PreferredBread.objects.filter(
                member_id__in={d.subscription.member_id for d in deliveries}
            ).prefetch_related("breads")
        }
        bread_names = dict(
            Bread.objects.filter(
                id__in={bread_id for bread_id, _ in distribution}
            ).values_list("id", "name")
        )

        locations = [
            cls._get_location_metrics(
                location_id=location_id,
                delivery_day=delivery_days.get(location_id),
                deliveries=location_deliveries,
                loaves={
                    bread_id: count
                    for (bread_id, loaf_location_id), count in distribution.items()
                    if loaf_location_id == location_id and count > 0
                },
                favourites_by_member_id=favourites_by_member_id,
                bread_names=bread_names,
                cache=cache,
            )
            for location_id, location_deliveries in deliveries_by_location.items()
        ]
        locations.sort(key=lambda location: location["pickup_location_name"])
        return {"locations": locations}

    @classmethod
    def _get_saved_distribution(
        cls, year: int, delivery_week: int
    ) -> dict[tuple[str, str], int]:
        return {
            (row.bread_id, row.pickup_location_id): row.count
            for row in BreadsPerPickupLocationPerWeek.objects.filter(
                year=year, delivery_week=delivery_week
            )
        }

    @classmethod
    def _get_location_metrics(
        cls,
        location_id: str,
        delivery_day: int | None,
        deliveries: list,
        loaves: dict[str, int],
        favourites_by_member_id: dict[str, list[Bread]],
        bread_names: dict[str, str],
        cache: dict,
    ) -> dict:
        loaves_left = dict(loaves)
        chosen_by_bread_id = Counter()
        statuses = Counter()
        assignment_log = []

        def log(delivery, status, bread_id, wanted_names):
            member = delivery.subscription.member
            statuses[status] += 1
            assignment_log.append(
                {
                    "member_name": f"{member.first_name} {member.last_name}",
                    "member_id": str(member.id),
                    "status": status,
                    "assigned_bread_id": bread_id,
                    "assigned_bread_name": (
                        bread_names.get(bread_id, "?") if bread_id else None
                    ),
                    "preferred_bread_names": wanted_names,
                }
            )

        for delivery in deliveries:
            if not delivery.bread_id:
                continue
            if loaves_left.get(delivery.bread_id, 0) > 0:
                loaves_left[delivery.bread_id] -= 1
                chosen_by_bread_id[delivery.bread_id] += 1
                log(delivery, "directly_chosen", delivery.bread_id, [])
            else:
                log(delivery, "no_match", None, [delivery.bread.name])

        open_slots = sorted(
            (delivery for delivery in deliveries if not delivery.bread_id),
            key=lambda delivery: (
                delivery.subscription.member.last_name or "",
                delivery.subscription.member.first_name or "",
            ),
        )
        favourites = [
            favourites_by_member_id.get(delivery.subscription.member_id, [])
            for delivery in open_slots
        ]
        bread_id_by_slot = cls._match_favourites(
            [[bread.id for bread in breads] for breads in favourites], loaves_left
        )
        for index, delivery in enumerate(open_slots):
            wanted_names = [bread.name for bread in favourites[index]]
            if not wanted_names:
                log(delivery, "no_favorites", None, [])
            elif index in bread_id_by_slot:
                log(delivery, "got_favorite", bread_id_by_slot[index], wanted_names)
            else:
                log(delivery, "no_match", None, wanted_names)

        satisfied = len(deliveries) - statuses["no_match"]
        return {
            "pickup_location_id": str(location_id),
            "pickup_location_name": TapirCache.get_pickup_location_by_id(
                cache=cache, pickup_location_id=location_id
            ).name,
            "delivery_day": delivery_day,
            "total_deliveries": len(deliveries),
            "directly_chosen": statuses["directly_chosen"],
            "no_favorites": statuses["no_favorites"],
            "got_favorite": statuses["got_favorite"],
            "satisfied": satisfied,
            "satisfied_percentage": round(satisfied / len(deliveries) * 100, 1),
            "no_match": statuses["no_match"],
            "bread_breakdown": sorted(
                (
                    {
                        "bread_id": bread_id,
                        "bread_name": bread_names.get(bread_id, "?"),
                        "count": count,
                        "directly_chosen": chosen_by_bread_id[bread_id],
                    }
                    for bread_id, count in loaves.items()
                ),
                key=lambda bread: bread["bread_name"],
            ),
            "assignment_log": assignment_log,
        }

    @classmethod
    def _match_favourites(
        cls, favourites: list[list[str]], loaves: dict[str, int]
    ) -> dict[int, str]:
        """
        The bread of each slot (by its index in favourites) that gets one, as
        many slots as possible: a slot gives its bread up to another when it
        can take a different favourite.
        """
        bread_id_by_slot = {}
        slots_by_bread_id = defaultdict(list)

        def assign(slot: int, tried: set[str]) -> bool:
            for bread_id in favourites[slot]:
                if bread_id in tried or not loaves.get(bread_id):
                    continue
                tried.add(bread_id)
                slots = slots_by_bread_id[bread_id]
                if len(slots) >= loaves[bread_id]:
                    moved = next((s for s in slots if assign(s, tried)), None)
                    if moved is None:
                        continue
                    slots.remove(moved)
                slots.append(slot)
                bread_id_by_slot[slot] = bread_id
                return True
            return False

        for slot in range(len(favourites)):
            assign(slot, set())
        return bread_id_by_slot

    @classmethod
    def log_satisfaction(
        cls,
        year: int,
        delivery_week: int,
        delivery_day: int | None,
        cache: dict,
    ) -> int:
        """
        Persist how well the plan that was just saved matches what members want.

        A station with no delivery day is left out: the model has no column for it.
        """
        metrics = cls.get_metrics(
            year=year,
            delivery_week=delivery_week,
            delivery_day=delivery_day,
            cache=cache,
        )
        loggable = [
            location
            for location in metrics["locations"]
            if location["delivery_day"] is not None
        ]
        if not loggable:
            return 0

        PreferenceSatisfactionLogging.objects.filter(
            year=year,
            delivery_week=delivery_week,
            pickup_location_id__in=[
                location["pickup_location_id"] for location in loggable
            ],
        ).delete()
        PreferenceSatisfactionLogging.objects.bulk_create(
            [
                PreferenceSatisfactionLogging(
                    year=year,
                    delivery_week=delivery_week,
                    delivery_day=location["delivery_day"],
                    pickup_location_id=location["pickup_location_id"],
                    percentage_satisfied=location["satisfied_percentage"],
                )
                for location in loggable
            ]
        )
        return len(loggable)
