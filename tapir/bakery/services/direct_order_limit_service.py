from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass

from tapir.bakery.models import (
    AvailableBreadsForDeliveryDay,
    BreadSpecificsPerDeliveryDay,
)
from tapir.bakery.services.bread_delivery_context_service import (
    BreadDeliveryContextService,
)
from tapir.bakery.services.oven_capacity_service import OvenCapacityService
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_parameter_value

CAPACITY_SOURCE_FIXED = "fixed"
CAPACITY_SOURCE_DAY_MAX = "day_max"
CAPACITY_SOURCE_GROUP_MAX = "group_max"
CAPACITY_SOURCE_BREAD_MAX = "bread_max"


@dataclass
class BreadDirectOrderLimit:
    bread_id: str
    bread_name: str
    group_id: str | None
    group_name: str | None
    # None when nothing bounds the bread that day: then it has no limit.
    total_capacity: int | None
    # None for a capacity that whole oven layers bound, not a setting.
    total_capacity_source: str | None
    min_remaining: int
    default_percent: int
    percent: int
    limit: int | None
    ordered: int
    # What is baked anyway beyond the orders and Min. Rest: the rest of the
    # day's Min. Stück, and of the last layer when the bread cannot share it
    # with others of its group. It matters only within a group.
    open_min_pieces: int
    # In a group: the amounts the bread can be baked in when it shares no
    # layer with the others. None: any amount.
    layer_sums: set[int] | None


@dataclass
class GroupDirectOrderLimit:
    group_id: str
    group_name: str
    # The breads that share the group's limit: those without a fixed amount.
    bread_ids: list[str]
    # The group's max, and what its breads with a fixed amount take of it.
    max_pieces: int | None
    fixed_pieces: int
    # max_pieces less fixed_pieces, or less if whole oven layers do not reach
    # that. None when nothing bounds the group.
    total_capacity: int | None
    min_remaining: int
    # The sum of its breads' open_min_pieces: baked anyway, so held back like
    # Min. Rest.
    open_min_pieces: int
    percent: int
    limit: int | None
    ordered: int


@dataclass
class _GroupCapacity:
    max_pieces: int | None
    fixed_pieces: int
    # What the breads without a fixed amount can reach together.
    total_capacity: int | None
    # The dicts below hold the breads without a fixed amount, by id: what each
    # can reach once the others have what they get in any case, ...
    capacities: dict[str, int | None]
    # ... what the oven holds of each, empty when that is unknown, ...
    most_in_oven: dict[str, int]
    # ... and see BreadDirectOrderLimit.layer_sums.
    layer_sums: dict[str, set[int]]


@dataclass
class DayDirectOrderLimits:
    breads: dict[str, BreadDirectOrderLimit]
    # Only groups with more than one bread that day and at least one without a
    # fixed amount.
    groups: dict[str, GroupDirectOrderLimit]

    def remaining(self, bread_id: str) -> int | None:
        """
        None means unlimited. A bread not offered that day has nothing left.
        A bread with a fixed amount does not share its group's limit.
        """
        bread = self.breads.get(bread_id)
        if bread is None:
            return 0
        remainders = []
        if bread.limit is not None:
            remainders.append(bread.limit - bread.ordered)
        group = self.groups.get(bread.group_id)
        if (
            group is not None
            and group.limit is not None
            and bread_id in group.bread_ids
        ):
            # Orders of the bread up to its own open minimum are baked anyway,
            # so they take nothing from the group's other breads, even when
            # those overbooked the group.
            group_left = max(group.limit - group.ordered, 0)
            group_remaining = group_left + bread.open_min_pieces
            if bread.layer_sums is not None:
                spoken_for = bread.ordered + bread.min_remaining
                group_remaining = (
                    OvenCapacityService.round_down(
                        spoken_for + group_remaining, bread.layer_sums
                    )
                    - spoken_for
                )
            remainders.append(group_remaining)
        return max(min(remainders), 0) if remainders else None

    def is_offered_to_members(self, bread_id: str) -> bool:
        """
        Whether members may order the bread at all that day, sold out or not.
        A bread they already chose stays offered even if its limit was lowered
        to 0 since.
        """
        bread = self.breads.get(bread_id)
        if bread is None:
            return False
        if bread.ordered > 0:
            return True
        limits = []
        if bread.limit is not None:
            limits.append(bread.limit)
        group = self.groups.get(bread.group_id)
        if (
            group is not None
            and group.limit is not None
            and bread_id in group.bread_ids
        ):
            limits.append(group.limit + bread.open_min_pieces)
        return min(limits) > 0 if limits else True


class DirectOrderLimitService:
    """
    How many loaves of a bread members may choose directly for one delivery
    day, counted over all pickup locations delivered that day.

    The limit is a percentage of the day's capacity less Min. Rest, rounded
    down. The capacity is, in this order: the day's fixed pieces, the day's
    max pieces, the group's max when the bread shares its group with other
    breads that day, the bread's own max. The oven bounds it further: only
    whole layers are baked, in one session or two (see OvenCapacityService).
    Without a max and without counts per layer the bread has no limit. The
    percentage is the day's, else the bread's.

    What the other breads of the group get in any case (their Min. Rest or
    day minimum, whichever is higher) cannot be baked of this bread, so it
    comes off the group's max, which also caps the day's max pieces.

    A group with several breads that day also has a limit of its own. As in
    the solver (C15 in solver_model), the group's max (the smallest max of
    its breads) bounds everything the group bakes, the fixed amounts of its
    breads included, so those come off first. What is left is shared by the
    breads without a fixed amount, less the sum of their Min. Rest and of
    the day minimums their own orders do not fill yet, at the highest
    percentage among them, so no bread's own percentage is cut by the
    group's. A bread with a fixed amount is bounded by that amount alone.
    """

    @classmethod
    def compute_limit(
        cls, percent: int, capacity: int | None, min_remaining: int
    ) -> int | None:
        if capacity is None:
            return None
        return percent * max(capacity - min_remaining, 0) // 100

    @classmethod
    def get_limits_for_day(
        cls,
        year: int,
        delivery_week: int,
        delivery_day: int,
        cache: dict,
        exclude_delivery_ids: Collection[str] = (),
    ) -> DayDirectOrderLimits:
        """
        exclude_delivery_ids leaves deliveries out of the counts, so a member
        changing a choice does not count against the bread they leave.
        """
        breads = [
            entry.bread
            for entry in AvailableBreadsForDeliveryDay.objects.filter(
                year=year,
                delivery_week=delivery_week,
                delivery_day=delivery_day,
                bread__is_active=True,
            )
            .select_related("bread", "bread__group")
            .order_by("bread__name")
        ]
        specifics_by_bread_id = {
            specifics.bread_id: specifics
            for specifics in BreadSpecificsPerDeliveryDay.objects.filter(
                year=year,
                delivery_week=delivery_week,
                delivery_day=delivery_day,
                bread_id__in=[bread.id for bread in breads],
            )
        }
        # A jokered slot is not delivered, so it does not count.
        ordered = BreadDeliveryContextService.count_chosen_breads_for_delivery_day(
            year=year,
            delivery_week=delivery_week,
            delivery_day=delivery_day,
            cache=cache,
            bread_ids=[bread.id for bread in breads],
            exclude_delivery_ids=exclude_delivery_ids,
        )

        stove_layers = cls._get_stove_layers(breads, cache=cache)

        members_by_group_id = defaultdict(list)
        for bread in breads:
            if bread.group_id is not None:
                members_by_group_id[bread.group_id].append(bread)
        # A bread alone in its group that day is planned on its own values.
        groups = {
            group_id: cls._get_group_capacity(
                members, specifics_by_bread_id, stove_layers
            )
            for group_id, members in members_by_group_id.items()
            if len(members) > 1
        }

        bread_limits = {}
        for bread in breads:
            specifics = specifics_by_bread_id.get(bread.id)
            group = groups.get(bread.group_id)
            capacity, capacity_source = cls._capacity(
                bread, specifics, group, stove_layers
            )
            min_remaining = cls._min_remaining(bread, specifics)
            layer_sums = group.layer_sums.get(bread.id) if group else None
            percent = (
                specifics.max_direct_order_percent
                if specifics and specifics.max_direct_order_percent is not None
                else bread.max_direct_order_percent
            )
            bread_limits[bread.id] = BreadDirectOrderLimit(
                bread_id=bread.id,
                bread_name=bread.name,
                group_id=bread.group_id,
                group_name=bread.group.name if bread.group else None,
                total_capacity=capacity,
                total_capacity_source=capacity_source,
                min_remaining=min_remaining,
                default_percent=bread.max_direct_order_percent,
                percent=percent,
                limit=cls.compute_limit(percent, capacity, min_remaining),
                ordered=ordered[bread.id],
                open_min_pieces=cls._open_min_pieces(
                    day_min=cls._day_min_pieces(specifics),
                    spoken_for=ordered[bread.id] + min_remaining,
                    layer_sums=layer_sums,
                ),
                layer_sums=layer_sums,
            )

        group_limits = {}
        for group_id, group in groups.items():
            sharing = [bread_limits[bread_id] for bread_id in group.capacities]
            if not sharing:
                continue
            percent = max(limit.percent for limit in sharing)
            min_remaining = sum(limit.min_remaining for limit in sharing)
            open_min_pieces = sum(limit.open_min_pieces for limit in sharing)
            group_limits[group_id] = GroupDirectOrderLimit(
                group_id=group_id,
                group_name=sharing[0].group_name,
                bread_ids=[limit.bread_id for limit in sharing],
                max_pieces=group.max_pieces,
                fixed_pieces=group.fixed_pieces,
                total_capacity=group.total_capacity,
                min_remaining=min_remaining,
                open_min_pieces=open_min_pieces,
                percent=percent,
                limit=cls.compute_limit(
                    percent, group.total_capacity, min_remaining + open_min_pieces
                ),
                ordered=sum(limit.ordered for limit in sharing),
            )

        return DayDirectOrderLimits(breads=bread_limits, groups=group_limits)

    @classmethod
    def _fixed_pieces(cls, specifics) -> int | None:
        return specifics.fixed_pieces if specifics else None

    @classmethod
    def _day_min_pieces(cls, specifics) -> int:
        """
        Only the day's: a grouped bread's own Min. Stück bounds the group's
        total from below, not the bread (see collect_solver_input).
        """
        return (specifics.min_pieces or 0) if specifics else 0

    @classmethod
    def _min_remaining(cls, bread, specifics) -> int:
        """Always baked, except for a bread set to an amount of 0, as in the solver."""
        if cls._fixed_pieces(specifics) == 0 or cls._own_max(bread, specifics) == 0:
            return 0
        if specifics and specifics.min_remaining_pieces is not None:
            return specifics.min_remaining_pieces
        return bread.min_remaining_pieces or 0

    @classmethod
    def _day_max_pieces(cls, specifics) -> int | None:
        return specifics.max_pieces if specifics else None

    @classmethod
    def _own_max(cls, bread, specifics) -> int | None:
        day_max = cls._day_max_pieces(specifics)
        return day_max if day_max is not None else bread.max_pieces

    @classmethod
    def _open_min_pieces(
        cls, day_min: int, spoken_for: int, layer_sums: set[int] | None
    ) -> int:
        baked = max(day_min, spoken_for)
        if layer_sums is not None:
            baked = OvenCapacityService.round_up(baked, layer_sums)
        return baked - spoken_for

    @classmethod
    def _get_stove_layers(cls, breads: list, cache: dict) -> int | None:
        """None when no bread says how many pieces a layer holds."""
        if not any(bread.pieces_per_stove_layer for bread in breads):
            return None
        return int(get_parameter_value(ParameterKeys.BAKERY_STOVE_LAYERS, cache=cache))

    @classmethod
    def _oven_amounts(cls, bread, stove_layers: int | None) -> set[int] | None:
        """What the oven can bake of the bread alone, None when that is unknown."""
        if stove_layers is None or not bread.pieces_per_stove_layer:
            return None
        sessions = OvenCapacityService.sessions_for_bread(
            bread.one_batch_can_be_baked_in_more_than_one_stove
        )
        return OvenCapacityService.layer_sums(
            bread.pieces_per_stove_layer, sessions * stove_layers
        )

    @classmethod
    def _get_group_capacity(
        cls, members: list, specifics_by_bread_id: dict, stove_layers: int | None
    ) -> _GroupCapacity:
        fixed = {}
        for bread in members:
            pieces = cls._fixed_pieces(specifics_by_bread_id.get(bread.id))
            if pieces is not None:
                fixed[bread.id] = pieces
        flexible = [bread for bread in members if bread.id not in fixed]
        max_pieces = min(
            (b.max_pieces for b in members if b.max_pieces is not None), default=None
        )
        total = (
            max(max_pieces - sum(fixed.values()), 0) if max_pieces is not None else None
        )

        layer_sums = {}
        most_in_oven = {}
        amounts = {b.id: cls._oven_amounts(b, stove_layers) for b in flexible}
        if flexible and None not in amounts.values():
            # As in the solver, a fixed amount goes into the oven only if it
            # can share a layer there.
            # A fixed amount overrides the day's maximum.
            baked = [
                bread
                for bread in members
                if fixed.get(
                    bread.id,
                    cls._day_max_pieces(specifics_by_bread_id.get(bread.id)),
                )
                != 0
            ]
            fixed_in_oven = [
                bread
                for bread in baked
                if bread.id in fixed and cls._can_share_a_layer(bread, baked)
            ]
            in_oven = flexible + fixed_in_oven
            pieces_fixed_in_oven = sum(fixed[bread.id] for bread in fixed_in_oven)
            room = total + pieces_fixed_in_oven if total is not None else None
            for bread in flexible:
                day_max = cls._day_max_pieces(specifics_by_bread_id.get(bread.id))
                if cls._can_share_a_layer(
                    bread, [other for other in in_oven if other in baked]
                ):
                    most = OvenCapacityService.round_down(room, amounts[bread.id])
                    most_in_oven[bread.id] = cls._smaller(most, day_max)
                else:
                    # Nothing else fills up its layers: only whole ones of its own.
                    layer_sums[bread.id] = amounts[bread.id]
                    most_in_oven[bread.id] = OvenCapacityService.round_down(
                        cls._smaller(room, day_max), amounts[bread.id]
                    )
            sessions = min(
                OvenCapacityService.MAX_SESSIONS,
                sum(
                    OvenCapacityService.sessions_for_bread(
                        bread.one_batch_can_be_baked_in_more_than_one_stove
                    )
                    for bread in in_oven
                ),
            )
            group_amounts = OvenCapacityService.layer_sums(
                {
                    pieces
                    for bread in in_oven
                    for pieces in bread.pieces_per_stove_layer
                },
                sessions * stove_layers,
            )
            total = max(
                OvenCapacityService.round_down(
                    cls._smaller(
                        room, sum(most_in_oven.values()) + pieces_fixed_in_oven
                    ),
                    group_amounts,
                )
                - pieces_fixed_in_oven,
                0,
            )

        guaranteed = {}
        for bread in flexible:
            specifics = specifics_by_bread_id.get(bread.id)
            guaranteed[bread.id] = max(
                cls._day_min_pieces(specifics), cls._min_remaining(bread, specifics)
            )
            if bread.id in layer_sums:
                guaranteed[bread.id] = OvenCapacityService.round_up(
                    guaranteed[bread.id], layer_sums[bread.id]
                )

        capacities = {}
        for bread in flexible:
            if total is None:
                capacities[bread.id] = None
                continue
            own = guaranteed[bread.id]
            left = total - (sum(guaranteed.values()) - own)
            if bread.id in layer_sums:
                left = OvenCapacityService.round_down(left, layer_sums[bread.id])
            capacities[bread.id] = max(
                cls._smaller(left, most_in_oven.get(bread.id)), own
            )

        return _GroupCapacity(
            max_pieces=max_pieces,
            fixed_pieces=sum(fixed.values()),
            total_capacity=total,
            capacities=capacities,
            most_in_oven=most_in_oven,
            layer_sums=layer_sums,
        )

    @classmethod
    def _can_share_a_layer(cls, bread, others: list) -> bool:
        """As can_share_a_layer in solver.groups, which needs ortools."""
        counts = set(bread.pieces_per_stove_layer or [])
        return any(
            counts & set(other.pieces_per_stove_layer or [])
            for other in others
            if other.id != bread.id
        )

    @classmethod
    def _smaller(cls, *values: int | None) -> int | None:
        return min((value for value in values if value is not None), default=None)

    @classmethod
    def _capacity(
        cls,
        bread,
        specifics,
        group: _GroupCapacity | None,
        stove_layers: int | None,
    ) -> tuple[int | None, str | None]:
        if cls._fixed_pieces(specifics) is not None:
            return specifics.fixed_pieces, CAPACITY_SOURCE_FIXED

        day_max = cls._day_max_pieces(specifics)
        if group is not None:
            capacity = group.capacities[bread.id]
            if day_max is not None and (capacity is None or day_max <= capacity):
                return day_max, CAPACITY_SOURCE_DAY_MAX
            in_oven = group.most_in_oven.get(bread.id)
            if capacity is None or capacity == in_oven != group.max_pieces:
                return capacity, None
            return capacity, CAPACITY_SOURCE_GROUP_MAX

        max_pieces = cls._own_max(bread, specifics)
        source = None
        if max_pieces is not None:
            source = (
                CAPACITY_SOURCE_DAY_MAX
                if day_max is not None
                else CAPACITY_SOURCE_BREAD_MAX
            )
        amounts = cls._oven_amounts(bread, stove_layers)
        if amounts is not None:
            in_oven = OvenCapacityService.round_down(max_pieces, amounts)
            if in_oven != max_pieces:
                return in_oven, None
        return max_pieces, source
