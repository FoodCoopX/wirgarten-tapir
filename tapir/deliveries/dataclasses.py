from dataclasses import dataclass


@dataclass(frozen=True)
class GrowingPeriodDeliveryBasis:
    number_of_months: int
    number_of_delivery_dates: int
