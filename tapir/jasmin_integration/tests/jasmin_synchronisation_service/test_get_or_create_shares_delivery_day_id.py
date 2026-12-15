import datetime
from unittest.mock import patch, Mock

from apps.commissioning.models import SharesDeliveryDay

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
)
from tapir.jasmin_integration.jasmin_api_client import JasminApiClient
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestGetOrCreateSharesDeliveryDayId(TapirIntegrationTest):
    NOW = datetime.datetime(2030, 3, 13, 12, 0, tzinfo=datetime.timezone.utc)
    WEEK_MONDAY = datetime.date(2030, 3, 18)

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(self, self.NOW)

    def test_getOrCreateSharesDeliveryDayId_endedDayWithSuccessor_returnsItWithoutReopeningIt(
        self, _: Mock
    ):
        ended_day = SharesDeliveryDay.objects.create(
            day_number=3,
            valid_from=datetime.date(2030, 1, 7),
            valid_until=datetime.date(2030, 3, 24),
        )
        SharesDeliveryDay.objects.create(
            day_number=3, valid_from=datetime.date(2030, 3, 25)
        )

        result = self._get_or_create()

        self.assertEqual(ended_day.id, result)
        ended_day.refresh_from_db()
        self.assertEqual(datetime.date(2030, 3, 24), ended_day.valid_until)

    def test_getOrCreateSharesDeliveryDayId_endedDayWithoutSuccessor_reopensIt(
        self, _: Mock
    ):
        ended_day = SharesDeliveryDay.objects.create(
            day_number=3,
            valid_from=datetime.date(2030, 1, 7),
            valid_until=datetime.date(2030, 3, 24),
        )

        result = self._get_or_create()

        self.assertEqual(ended_day.id, result)
        ended_day.refresh_from_db()
        self.assertIsNone(ended_day.valid_until)

    def _get_or_create(self) -> str | None:
        return JasminSynchronisationService.get_or_create_shares_delivery_day_id(
            api=JasminApiClient(user=MemberFactory.create(is_superuser=True)),
            day_number=3,
            week_monday=self.WEEK_MONDAY,
        )
