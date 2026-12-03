import datetime
from unittest.mock import patch, MagicMock

from django.utils import timezone

from tapir.utils.services import subscription_importer
from tapir.utils.services.subscription_importer import SubscriptionImporter
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, SubscriptionFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest

NOW = timezone.make_aware(datetime.datetime(2026, 11, 26, 14, 0))


@patch.object(subscription_importer, "get_now", autospec=True, return_value=NOW)
class TestGetCancellationTs(TapirUnitTest):
    @staticmethod
    def _build_growing_period():
        return GrowingPeriodFactory.build(
            start_date=datetime.date(2026, 1, 1), end_date=datetime.date(2026, 12, 31)
        )

    def test_getCancellationTs_cellFilled_returnsCellValue(self, _: MagicMock):
        cancellation_ts = SubscriptionImporter.get_cancellation_ts(
            cancellation_cell="2026-10-15 09:30",
            end_date=datetime.date(2026, 12, 21),
            growing_period=self._build_growing_period(),
            existing_subscription=None,
        )

        self.assertEqual(
            timezone.make_aware(datetime.datetime(2026, 10, 15, 9, 30)),
            cancellation_ts,
        )

    def test_getCancellationTs_cellEmptyAndEndsAtPeriodEnd_returnsNone(
        self, _: MagicMock
    ):
        cancellation_ts = SubscriptionImporter.get_cancellation_ts(
            cancellation_cell="",
            end_date=datetime.date(2026, 12, 31),
            growing_period=self._build_growing_period(),
            existing_subscription=None,
        )

        self.assertIsNone(cancellation_ts)

    def test_getCancellationTs_cellEmptyAndEndsBeforePeriodEnd_returnsNow(
        self, _: MagicMock
    ):
        cancellation_ts = SubscriptionImporter.get_cancellation_ts(
            cancellation_cell="",
            end_date=datetime.date(2026, 12, 21),
            growing_period=self._build_growing_period(),
            existing_subscription=None,
        )

        self.assertEqual(NOW, cancellation_ts)

    def test_getCancellationTs_existingSubscriptionAlreadyCancelled_keepsExistingValue(
        self, _: MagicMock
    ):
        existing_cancellation_ts = timezone.make_aware(
            datetime.datetime(2026, 11, 20, 10, 0)
        )
        existing_subscription = SubscriptionFactory.build(
            cancellation_ts=existing_cancellation_ts
        )

        cancellation_ts = SubscriptionImporter.get_cancellation_ts(
            cancellation_cell="",
            end_date=datetime.date(2026, 12, 21),
            growing_period=self._build_growing_period(),
            existing_subscription=existing_subscription,
        )

        self.assertEqual(existing_cancellation_ts, cancellation_ts)
