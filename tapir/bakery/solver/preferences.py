from collections import Counter, defaultdict
from collections.abc import Collection
from fractions import Fraction

from tapir.bakery.models import BreadDelivery, PreferredBread
from tapir.bakery.services.bread_delivery_context_service import (
    BreadDeliveryContextService,
)


def get_member_preferences(
    year: int,
    delivery_week: int,
    delivery_day: int | None = None,
    cache: dict | None = None,
    extrapolation_threshold_percent: int | None = None,
    available_bread_ids: Collection = (),
) -> list[dict]:
    """
    Only members whose deliveries have bread=None: a bread the member chose
    directly is already handled by the solver as fixed_demand.

    One entry per open slot, as PreferenceSatisfactionService counts them:
    member_id, location_id, preferred_bread_ids and extrapolated.
    With extrapolation_threshold_percent, members without favourites get
    assumed ones, see extrapolate_preferences.
    """
    if cache is None:
        cache = {}

    deliveries_by_location = (
        BreadDeliveryContextService.get_deliveries_by_location_for_week(
            year=year,
            delivery_week=delivery_week,
            cache=cache,
            queryset=BreadDelivery.objects.filter(bread__isnull=True),
            delivery_day=delivery_day,
        )
    )

    if not deliveries_by_location:
        return []

    open_slots_by_location = {
        location_id: Counter(
            delivery.subscription.member_id for delivery in location_deliveries
        )
        for location_id, location_deliveries in deliveries_by_location.items()
    }
    member_ids = {
        member_id for slots in open_slots_by_location.values() for member_id in slots
    }

    preferred_qs = PreferredBread.objects.filter(
        member_id__in=member_ids
    ).prefetch_related("breads")

    result = []
    for pref in preferred_qs:
        member_id = pref.member_id
        # .all() reads the prefetch cache; any other method queries per member.
        bread_ids = [bread.id for bread in pref.breads.all()]
        if not bread_ids:
            continue
        for location_id, open_slots in open_slots_by_location.items():
            result += [
                {
                    "member_id": member_id,
                    "location_id": location_id,
                    "preferred_bread_ids": bread_ids,
                    "extrapolated": False,
                }
                for _ in range(open_slots[member_id])
            ]

    if extrapolation_threshold_percent is None:
        return result

    return result + extrapolate_preferences(
        result,
        open_slots_by_location,
        set(available_bread_ids),
        extrapolation_threshold_percent,
    )


def extrapolate_preferences(
    preferences: list[dict],
    open_slots_by_location: dict[str, Counter],
    available_bread_ids: set,
    threshold_percent: int,
) -> list[dict]:
    """
    At a pickup location where at least threshold_percent of the members
    with open slots gave favourites, each open slot of a member without
    favourites gets one assumed favourite, so that the assumed ones follow the
    ratio of the given ones. Several favourites of a slot count in part. Only
    breads baked that day count. The entries are marked extrapolated.

    open_slots_by_location: how many open slots each member has there.
    """
    extrapolated = []
    for location_id, open_slots in open_slots_by_location.items():
        given = [
            preference
            for preference in preferences
            if preference["location_id"] == location_id
        ]
        members_with_favourites = {preference["member_id"] for preference in given}
        slots_without = [
            member_id
            for member_id in sorted(open_slots, key=str)
            if member_id not in members_with_favourites
            for _ in range(open_slots[member_id])
        ]
        if not slots_without:
            continue
        if len(members_with_favourites) * 100 < threshold_percent * len(open_slots):
            continue

        shares = defaultdict(Fraction)
        for preference in given:
            breads = [
                bread_id
                for bread_id in preference["preferred_bread_ids"]
                if bread_id in available_bread_ids
            ]
            for bread_id in breads:
                shares[bread_id] += Fraction(1, len(breads))
        if not shares:
            continue

        assumed_breads = _share_out(shares, len(slots_without))
        extrapolated += [
            {
                "member_id": member_id,
                "location_id": location_id,
                "preferred_bread_ids": [bread_id],
                "extrapolated": True,
            }
            for member_id, bread_id in zip(slots_without, assumed_breads)
        ]
    return extrapolated


def _share_out(shares: dict, count: int) -> list:
    """
    count breads in the ratio of shares, by the largest remainder; ties go to
    the larger share, then to the lower bread id, so the result is stable.
    """
    total = sum(shares.values())
    quotas = {bread_id: share * count / total for bread_id, share in shares.items()}
    counts = {bread_id: int(quota) for bread_id, quota in quotas.items()}
    by_remainder = sorted(
        shares,
        key=lambda bread_id: (
            -(quotas[bread_id] - counts[bread_id]),
            -shares[bread_id],
            str(bread_id),
        ),
    )
    for bread_id in by_remainder[: count - sum(counts.values())]:
        counts[bread_id] += 1
    return [
        bread_id
        for bread_id in sorted(
            counts, key=lambda bread_id: (-counts[bread_id], str(bread_id))
        )
        for _ in range(counts[bread_id])
    ]
