from collections.abc import Collection


class OvenCapacityService:
    """
    Which amounts of a bread the oven can bake: only whole layers, each
    holding one of the bread's counts per layer.

    Not part of the solver package, which needs the optional ortools: the
    limits on direct orders need these amounts without it.
    """

    # The most oven sessions the solver plans for a day.
    MAX_SESSIONS = 10

    @classmethod
    def sessions_for_bread(
        cls, can_span_sessions: bool, max_sessions: int = MAX_SESSIONS
    ) -> int:
        """As C10 and C11 in solver_model: one session, or two if it may be split."""
        return min(max_sessions, 2 if can_span_sessions else 1)

    @classmethod
    def layer_sums(cls, pieces_per_layer: Collection[int], layers: int) -> set[int]:
        """The amounts above 0 that up to this many layers add up to."""
        reachable = {0}
        for _ in range(layers):
            reachable |= {
                amount + pieces for amount in reachable for pieces in pieces_per_layer
            }
        reachable.discard(0)
        return reachable

    @classmethod
    def round_down(cls, amount: int | None, amounts: Collection[int]) -> int:
        """The largest of the amounts within the given one, None being no bound."""
        return max((a for a in amounts if amount is None or a <= amount), default=0)

    @classmethod
    def round_up(cls, amount: int, amounts: Collection[int]) -> int:
        """
        The smallest of the amounts that covers the given one, which is
        returned itself when it is 0 or none covers it.
        """
        if amount <= 0:
            return amount
        return min((a for a in amounts if a >= amount), default=amount)
