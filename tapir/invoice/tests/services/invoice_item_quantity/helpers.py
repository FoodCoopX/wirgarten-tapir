import datetime

from tapir.wirgarten.models import Payment

PRODUCT_TYPE_NAME = "Ernteanteile"


def day(month: int, day_of_month: int = 1) -> datetime.date:
    return datetime.date(year=2026, month=month, day=day_of_month)


def create_payment(
    payment_type: str = PRODUCT_TYPE_NAME,
    range_start: datetime.date | None = None,
    range_end: datetime.date | None = None,
) -> Payment:
    return Payment(
        type=payment_type,
        subscription_payment_range_start=range_start,
        subscription_payment_range_end=range_end,
    )
