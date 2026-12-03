import datetime

from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.tests.factories import GrowingPeriodFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestGetGrowingPeriodOwningWeek(TapirIntegrationTest):
    def test_getGrowingPeriodOwningWeek_dateInsidePeriodWeek_returnsPeriodContainingTheDate(
        self,
    ):
        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )

        result = TapirCache.get_growing_period_owning_week(
            reference_date=datetime.date(year=2026, month=6, day=12), cache={}
        )

        self.assertEqual(growing_period, result)

    def test_getGrowingPeriodOwningWeek_dateAfterPeriodEndButThursdayInsidePeriod_returnsPreviousPeriod(
        self,
    ):
        growing_period_2026 = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=1, day=1),
            end_date=datetime.date(year=2027, month=12, day=31),
        )

        result = TapirCache.get_growing_period_owning_week(
            reference_date=datetime.date(year=2027, month=1, day=1), cache={}
        )

        self.assertEqual(growing_period_2026, result)

    def test_getGrowingPeriodOwningWeek_dateBeforePeriodStartButThursdayInsidePeriod_returnsNextPeriod(
        self,
    ):
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2029, month=1, day=1),
            end_date=datetime.date(year=2029, month=12, day=31),
        )
        growing_period_2030 = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2030, month=1, day=1),
            end_date=datetime.date(year=2030, month=12, day=31),
        )

        result = TapirCache.get_growing_period_owning_week(
            reference_date=datetime.date(year=2029, month=12, day=31), cache={}
        )

        self.assertEqual(growing_period_2030, result)

    def test_getGrowingPeriodOwningWeek_thursdayOutsideAllPeriods_returnsNone(
        self,
    ):
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=1, day=1),
            end_date=datetime.date(year=2027, month=12, day=31),
        )

        result = TapirCache.get_growing_period_owning_week(
            reference_date=datetime.date(year=2027, month=1, day=1), cache={}
        )

        self.assertIsNone(result)
