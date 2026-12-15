import datetime

from tapir.deliveries.dataclasses import GrowingPeriodDeliveryBasis
from tapir.deliveries.services.delivery_date_calculator import DeliveryDateCalculator
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.subscriptions.services.delivery_price_calculator import (
    DeliveryPriceCalculator,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_from_cache_or_compute, get_monday
from tapir.wirgarten.models import GrowingPeriod, ProductType


class GrowingPeriodDeliveryDateCounter:
    @classmethod
    def get_basis(
        cls,
        member_id: str,
        product_type: ProductType,
        reference_date: datetime.date,
        cache: dict,
    ) -> GrowingPeriodDeliveryBasis:
        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=reference_date, cache=cache
        )
        pickup_location_id = (
            MemberPickupLocationGetter.get_member_pickup_location_id_from_cache(
                member_id=member_id, reference_date=reference_date, cache=cache
            )
        )
        if growing_period is None or pickup_location_id is None:
            return GrowingPeriodDeliveryBasis(
                number_of_months=0, number_of_delivery_dates=0
            )

        return GrowingPeriodDeliveryBasis(
            number_of_months=DeliveryPriceCalculator.get_number_of_months_in_growing_period(
                growing_period
            ),
            number_of_delivery_dates=cls.count_delivery_dates_in_growing_period(
                pickup_location_id=pickup_location_id,
                product_type=product_type,
                growing_period=growing_period,
                cache=cache,
            ),
        )

    @classmethod
    def count_delivery_dates_in_growing_period(
        cls,
        pickup_location_id: str,
        product_type: ProductType,
        growing_period: GrowingPeriod,
        cache: dict,
    ) -> int:
        counts = get_from_cache_or_compute(
            cache, "growing_period_delivery_date_counts", lambda: {}
        )
        return get_from_cache_or_compute(
            counts,
            (pickup_location_id, product_type.id, growing_period.id),
            lambda: cls._compute_delivery_dates_in_growing_period(
                pickup_location_id=pickup_location_id,
                product_type=product_type,
                growing_period=growing_period,
                cache=cache,
            ),
        )

    @classmethod
    def _compute_delivery_dates_in_growing_period(
        cls,
        pickup_location_id: str,
        product_type: ProductType,
        growing_period: GrowingPeriod,
        cache: dict,
    ) -> int:
        number_of_deliveries = 0

        # Counts one delivery per week at most, by delivery date, like MonthlyDeliveryDateCounter.
        # The search starts on the Sunday before, so that a delivery on Monday is found;
        # a result on or after next Monday means the week isn't delivered
        # (e.g. biweekly or week without delivery).
        for monday in cls._get_mondays_of_weeks_overlapping_growing_period(
            growing_period
        ):
            delivery_date = (
                DeliveryDateCalculator.get_next_delivery_date_for_product_type(
                    reference_date=monday - datetime.timedelta(days=1),
                    pickup_location_id=pickup_location_id,
                    product_type=product_type,
                    check_for_weeks_without_delivery=True,
                    cache=cache,
                )
            )
            if delivery_date is None:
                break
            if delivery_date >= monday + datetime.timedelta(days=7):
                continue
            if growing_period.start_date <= delivery_date <= growing_period.end_date:
                number_of_deliveries += 1

        return number_of_deliveries

    @classmethod
    def _get_mondays_of_weeks_overlapping_growing_period(
        cls, growing_period: GrowingPeriod
    ) -> list[datetime.date]:
        mondays = []
        monday = get_monday(growing_period.start_date)
        while monday <= growing_period.end_date:
            mondays.append(monday)
            monday += datetime.timedelta(days=7)
        return mondays
