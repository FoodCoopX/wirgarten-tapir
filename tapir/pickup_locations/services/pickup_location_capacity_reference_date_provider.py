import datetime

from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.service.get_next_delivery_date import get_next_delivery_date


class PickupLocationCapacityReferenceDateProvider:
    @classmethod
    def get_reference_date(cls, cache: dict) -> datetime.date:
        next_delivery_date = get_next_delivery_date(cache=cache)
        if (
            TapirCache.get_growing_period_at_date(
                reference_date=next_delivery_date, cache=cache
            )
            is not None
        ):
            return next_delivery_date

        next_growing_period = TapirCache.get_first_growing_period_starting_after(
            reference_date=next_delivery_date, cache=cache
        )
        if next_growing_period is None:
            return next_delivery_date

        return get_next_delivery_date(
            reference_date=next_growing_period.start_date, cache=cache
        )
