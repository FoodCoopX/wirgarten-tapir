import datetime
from unittest.mock import patch, Mock

from apps.commissioning.models import ShareType
from apps.commissioning.models.choices import DeliveryCycleOptions, ShareOptions

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
)
from tapir.jasmin_integration.jasmin_api_client import JasminApiClient
from tapir.wirgarten.constants import WEEKLY
from tapir.wirgarten.tests.factories import MemberFactory, ProductTypeFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestSynchroniseProductTypes(TapirIntegrationTest):
    NOW = datetime.datetime(2030, 3, 13, 12, 0, tzinfo=datetime.timezone.utc)
    CHANGES_MONDAY = datetime.date(2030, 3, 18)

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(self, self.NOW)

    def test_synchroniseProductTypes_newProductType_createsShareTypeWithoutShareOption(
        self, _: Mock
    ):
        ProductTypeFactory.create(name="Ernteanteil", delivery_cycle=WEEKLY[0])
        ProductTypeFactory.create(name="Fleischanteil", delivery_cycle=WEEKLY[0])

        self._synchronise()

        self.assertEqual(
            {"Ernteanteil": None, "Fleischanteil": None},
            dict(ShareType.objects.values_list("name", "share_option")),
        )

    def test_synchroniseProductTypes_endedShareTypeWithShareOption_reopensItAndKeepsTheShareOption(
        self, _: Mock
    ):
        ProductTypeFactory.create(name="Fleischanteil", delivery_cycle=WEEKLY[0])
        share_type = ShareType.objects.create(
            name="Fleischanteil",
            short_name="Fleischanteil",
            delivery_cycle=DeliveryCycleOptions.WEEKLY,
            share_option=ShareOptions.CHICKEN_SHARE,
            valid_from=datetime.date(2030, 1, 7),
            valid_until=datetime.date(2030, 3, 17),
        )

        self._synchronise()

        share_type.refresh_from_db()
        self.assertIsNone(share_type.valid_until)
        self.assertEqual(ShareOptions.CHICKEN_SHARE, share_type.share_option)

    def _synchronise(self):
        JasminSynchronisationService.synchronise_product_types(
            api=JasminApiClient(user=MemberFactory.create(is_superuser=True)),
            changes_monday=self.CHANGES_MONDAY,
        )
