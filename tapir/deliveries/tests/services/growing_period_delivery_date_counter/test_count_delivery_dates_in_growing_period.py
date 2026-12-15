import datetime
from unittest.mock import patch, MagicMock

from tapir.deliveries.services.delivery_date_calculator import DeliveryDateCalculator
from tapir.deliveries.services.growing_period_delivery_date_counter import (
    GrowingPeriodDeliveryDateCounter,
)
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, ProductTypeFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    DeliveryDateCalculator, "get_next_delivery_date_for_product_type", autospec=True
)
class TestCountDeliveryDatesInGrowingPeriod(TapirUnitTest):
    # Mondays of the 4 weeks: 4.1., 11.1., 18.1., 25.1.
    START_DATE = datetime.date(year=2027, month=1, day=4)
    END_DATE = datetime.date(year=2027, month=1, day=31)

    @classmethod
    def _count(
        cls,
        cache: dict | None = None,
        start_date: datetime.date = START_DATE,
        end_date: datetime.date = END_DATE,
    ) -> int:
        return GrowingPeriodDeliveryDateCounter.count_delivery_dates_in_growing_period(
            pickup_location_id="test_pickup_location_id",
            product_type=ProductTypeFactory.build(id="test_product_type_id"),
            growing_period=GrowingPeriodFactory.build(
                id="test_growing_period_id",
                start_date=start_date,
                end_date=end_date,
            ),
            cache={} if cache is None else cache,
        )

    @staticmethod
    def _deliver_on_fridays_except(
        mock_get_next_delivery_date: MagicMock,
        skipped_fridays: set[datetime.date],
    ) -> None:
        def get_next_delivery_date(reference_date: datetime.date, **_) -> datetime.date:
            friday = reference_date + datetime.timedelta(days=5)
            while friday in skipped_fridays:
                friday += datetime.timedelta(days=7)
            return friday

        mock_get_next_delivery_date.side_effect = get_next_delivery_date

    def test_countDeliveryDatesInGrowingPeriod_deliveryEveryWeek_countsAllWeeks(
        self, mock_get_next_delivery_date: MagicMock
    ):
        self._deliver_on_fridays_except(
            mock_get_next_delivery_date=mock_get_next_delivery_date,
            skipped_fridays=set(),
        )

        self.assertEqual(4, self._count())

    def test_countDeliveryDatesInGrowingPeriod_skippedWeek_notCounted(
        self, mock_get_next_delivery_date: MagicMock
    ):
        self._deliver_on_fridays_except(
            mock_get_next_delivery_date=mock_get_next_delivery_date,
            skipped_fridays={datetime.date(year=2027, month=1, day=15)},
        )

        self.assertEqual(3, self._count())

    def test_countDeliveryDatesInGrowingPeriod_default_searchesFromSundayAndSkipsWeeksWithoutDelivery(
        self, mock_get_next_delivery_date: MagicMock
    ):
        self._deliver_on_fridays_except(
            mock_get_next_delivery_date=mock_get_next_delivery_date,
            skipped_fridays=set(),
        )

        self._count()

        first_call = mock_get_next_delivery_date.call_args_list[0].kwargs
        self.assertEqual(
            datetime.date(year=2027, month=1, day=3), first_call["reference_date"]
        )
        self.assertEqual("test_pickup_location_id", first_call["pickup_location_id"])
        self.assertTrue(first_call["check_for_weeks_without_delivery"])

    def test_countDeliveryDatesInGrowingPeriod_noMoreDelivery_stopsCounting(
        self, mock_get_next_delivery_date: MagicMock
    ):
        mock_get_next_delivery_date.side_effect = [
            datetime.date(year=2027, month=1, day=8),
            None,
        ]

        self.assertEqual(1, self._count())
        self.assertEqual(2, mock_get_next_delivery_date.call_count)

    def test_countDeliveryDatesInGrowingPeriod_calledTwiceWithSameCache_computesOnce(
        self, mock_get_next_delivery_date: MagicMock
    ):
        self._deliver_on_fridays_except(
            mock_get_next_delivery_date=mock_get_next_delivery_date,
            skipped_fridays=set(),
        )
        cache = {}

        self._count(cache=cache)
        result = self._count(cache=cache)

        self.assertEqual(4, result)
        self.assertEqual(4, mock_get_next_delivery_date.call_count)

    def test_countDeliveryDatesInGrowingPeriod_periodStartsAndEndsMidWeek_countsDeliveriesByDate(
        self, mock_get_next_delivery_date: MagicMock
    ):
        self._deliver_on_fridays_except(
            mock_get_next_delivery_date=mock_get_next_delivery_date,
            skipped_fridays=set(),
        )

        self.assertEqual(
            3,
            self._count(
                start_date=datetime.date(year=2027, month=1, day=1),
                end_date=datetime.date(year=2027, month=1, day=20),
            ),
            "Fridays 1.1., 8.1. and 15.1. are in the growing period, 22.1. isn't",
        )

    def test_countDeliveryDatesInGrowingPeriod_deliveryBeforeStartInFirstWeek_notCounted(
        self, mock_get_next_delivery_date: MagicMock
    ):
        self._deliver_on_fridays_except(
            mock_get_next_delivery_date=mock_get_next_delivery_date,
            skipped_fridays=set(),
        )

        self.assertEqual(
            2,
            self._count(
                start_date=datetime.date(year=2027, month=1, day=2),
                end_date=datetime.date(year=2027, month=1, day=17),
            ),
            "Friday 1.1. is before the growing period, 8.1. and 15.1. are in it",
        )
