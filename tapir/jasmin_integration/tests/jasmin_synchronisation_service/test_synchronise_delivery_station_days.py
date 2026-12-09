import datetime
from unittest.mock import patch, Mock

from apps.commissioning.models import (
    DeliveryStation,
    DeliveryStationDay,
    SharesDeliveryDay,
)

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
)
from tapir.jasmin_integration.jasmin_api_client import JasminApiClient
from tapir.wirgarten.models import PickupLocationOpeningTime
from tapir.wirgarten.tests.factories import MemberFactory, PickupLocationFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestSynchroniseDeliveryStationDays(TapirIntegrationTest):
    NOW = datetime.datetime(2030, 3, 13, 12, 0, tzinfo=datetime.timezone.utc)
    DAY_NUMBER = 3

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(self, self.NOW)
        pickup_location = PickupLocationFactory.create(name="Abholort Nord")
        PickupLocationOpeningTime.objects.create(
            pickup_location=pickup_location,
            day_of_week=self.DAY_NUMBER,
            open_time=datetime.time(hour=14),
            close_time=datetime.time(hour=18),
        )
        self.station = DeliveryStation.objects.create(short_name="Abholort Nord")

    def test_synchroniseDeliveryStationDays_weekBeforeRestartOfDeliveryDay_keepsTheStationDayEnded(
        self, _: Mock
    ):
        ended_day, successor_day = self._create_restarted_delivery_day(
            restart_monday=datetime.date(2030, 3, 25)
        )
        ended_station_day = self._create_station_day(
            delivery_day=ended_day,
            valid_from=datetime.date(2030, 1, 7),
            valid_until=datetime.date(2030, 3, 24),
        )
        self._create_station_day(
            delivery_day=successor_day, valid_from=datetime.date(2030, 3, 25)
        )

        self._synchronise(delivery_date=datetime.date(2030, 3, 21))

        ended_station_day.refresh_from_db()
        self.assertEqual(datetime.date(2030, 3, 24), ended_station_day.valid_until)
        self.assertEqual(2, DeliveryStationDay.objects.count())

    def test_synchroniseDeliveryStationDays_weekBeforeRestartWithoutStationDay_createsOneEndingWithTheDeliveryDay(
        self, _: Mock
    ):
        ended_day, _successor_day = self._create_restarted_delivery_day(
            restart_monday=datetime.date(2030, 3, 25)
        )

        self._synchronise(delivery_date=datetime.date(2030, 3, 21))

        self.assertEqual(
            [
                (
                    ended_day.id,
                    datetime.date(2030, 3, 18),
                    datetime.date(2030, 3, 24),
                )
            ],
            list(
                DeliveryStationDay.objects.values_list(
                    "delivery_day_id", "valid_from", "valid_until"
                )
            ),
        )

    def test_synchroniseDeliveryStationDays_deliveryDayEndsBeforeFirstChangeableWeek_createsNoStationDay(
        self, _: Mock
    ):
        self._create_restarted_delivery_day(restart_monday=datetime.date(2030, 3, 18))

        self._synchronise(delivery_date=datetime.date(2030, 3, 14))

        self.assertFalse(DeliveryStationDay.objects.exists())

    def _create_restarted_delivery_day(
        self, restart_monday: datetime.date
    ) -> tuple[SharesDeliveryDay, SharesDeliveryDay]:
        ended_day = SharesDeliveryDay.objects.create(
            day_number=self.DAY_NUMBER,
            valid_from=datetime.date(2030, 1, 7),
            valid_until=restart_monday - datetime.timedelta(days=1),
        )
        successor_day = SharesDeliveryDay.objects.create(
            day_number=self.DAY_NUMBER, valid_from=restart_monday
        )
        return ended_day, successor_day

    def _create_station_day(
        self,
        delivery_day: SharesDeliveryDay,
        valid_from: datetime.date,
        valid_until: datetime.date | None = None,
    ) -> DeliveryStationDay:
        return DeliveryStationDay.objects.create(
            delivery_station=self.station,
            delivery_day=delivery_day,
            pickup_time_begin=datetime.time(hour=14),
            pickup_time_end=datetime.time(hour=18),
            tour_number=1,
            stop_order=1,
            valid_from=valid_from,
            valid_until=valid_until,
        )

    @staticmethod
    def _synchronise(delivery_date: datetime.date):
        JasminSynchronisationService.synchronise_delivery_station_days(
            api=JasminApiClient(user=MemberFactory.create(is_superuser=True)),
            delivery_date=delivery_date,
            cache={},
        )
