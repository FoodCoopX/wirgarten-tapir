from django_filters import OrderingFilter


class SecondaryOrderingFilter(OrderingFilter):
    """
    Orders by the secondary fields, in the direction of the primary field, when the primary field is equal.
    """

    def __init__(
        self,
        *args,
        default_ordering: tuple[str, ...],
        secondary_ordering: tuple[str, ...],
        **kwargs,
    ):
        self.default_ordering = default_ordering
        self.secondary_ordering = secondary_ordering
        super().__init__(*args, **kwargs)

    def filter(self, qs, value):
        ordering = (
            [self.get_ordering_value(v) for v in value]
            if value
            else list(self.default_ordering)
        )
        direction = "-" if ordering[0].startswith("-") else ""
        return qs.order_by(
            *ordering, *[f"{direction}{field}" for field in self.secondary_ordering]
        )
