import datetime

from tapir.deliveries.services.growing_period_delivery_date_counter import (
    GrowingPeriodDeliveryDateCounter,
)
from tapir.wirgarten.tests.factories import GrowingPeriodFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestGetMondaysOfWeeksOverlappingGrowingPeriod(TapirUnitTest):
    def test_getMondaysOfWeeksOverlappingGrowingPeriod_periodStartsAndEndsMidWeek_includesPartialFirstAndLastWeek(
        self,
    ):
        growing_period = GrowingPeriodFactory.build(
            start_date=datetime.date(year=2027, month=1, day=1),
            end_date=datetime.date(year=2027, month=1, day=19),
        )

        self.assertEqual(
            [
                datetime.date(year=2026, month=12, day=28),
                datetime.date(year=2027, month=1, day=4),
                datetime.date(year=2027, month=1, day=11),
                datetime.date(year=2027, month=1, day=18),
            ],
            GrowingPeriodDeliveryDateCounter._get_mondays_of_weeks_overlapping_growing_period(
                growing_period
            ),
        )

    def test_getMondaysOfWeeksOverlappingGrowingPeriod_periodStartsOnMondayEndsOnSunday_returnsExactWeeks(
        self,
    ):
        growing_period = GrowingPeriodFactory.build(
            start_date=datetime.date(year=2027, month=1, day=4),
            end_date=datetime.date(year=2027, month=1, day=17),
        )

        self.assertEqual(
            [
                datetime.date(year=2027, month=1, day=4),
                datetime.date(year=2027, month=1, day=11),
            ],
            GrowingPeriodDeliveryDateCounter._get_mondays_of_weeks_overlapping_growing_period(
                growing_period
            ),
        )
