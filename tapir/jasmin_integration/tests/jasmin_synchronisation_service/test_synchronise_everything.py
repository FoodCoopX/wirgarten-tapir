import datetime
from unittest.mock import patch, Mock

from apps.commissioning.models import (
    DeliveryStation,
    DeliveryStationDay,
    ShareImportBatch,
    ShareType,
    ShareTypeVariation,
    ShareTypeVariationGrossPrice,
)
from django.db import transaction

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager

from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
    JasminSynchronisationException,
)
from tapir.wirgarten.constants import WEEKLY
from tapir.wirgarten.models import PickupLocationOpeningTime
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    MemberPickupLocationFactory,
    PickupLocationFactory,
    ProductFactory,
    ProductPriceFactory,
    ProductTypeFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestSynchroniseEverything(TapirIntegrationTest):
    NOW = datetime.datetime(2030, 3, 13, 12, 0, tzinfo=datetime.timezone.utc)

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(self, self.NOW)

    def test_synchroniseEverything_default_createsJasminObjectsAndAppliesDeliveries(
        self, _: Mock
    ):
        admin = self._create_tapir_data(
            product_names=["S-Ernteanteil", "L-Ernteanteil"]
        )

        warnings = JasminSynchronisationService.synchronise_everything(user=admin)

        self.assertEqual([], warnings)
        self.assertEqual(
            {"Abholort Nord"},
            set(DeliveryStation.objects.values_list("short_name", flat=True)),
        )
        self.assertEqual(
            ["Ernteanteil"], list(ShareType.objects.values_list("name", flat=True))
        )
        self.assertEqual(
            {"S-Ernteanteil", "L-Ernteanteil"},
            set(ShareTypeVariation.objects.values_list("description", flat=True)),
        )
        self.assertEqual(2, ShareTypeVariationGrossPrice.objects.count())
        self.assertTrue(DeliveryStationDay.objects.exists())
        self.assertEqual(
            JasminSynchronisationService.NUMBER_OF_DELIVERIES_TO_SYNCHRONISE,
            ShareImportBatch.objects.filter(
                status=ShareImportBatch.STATUS_APPLIED
            ).count(),
        )

    def test_synchroniseEverything_runTwice_secondRunChangesNothing(self, _: Mock):
        admin = self._create_tapir_data(product_names=["L-Ernteanteil"])
        JasminSynchronisationService.synchronise_everything(user=admin)
        counts_after_first_run = self._count_jasmin_objects()

        warnings = JasminSynchronisationService.synchronise_everything(user=admin)

        self.assertEqual([], warnings)
        self.assertEqual(counts_after_first_run, self._count_jasmin_objects())

    def test_synchroniseEverything_productSizeNotSupported_raisesException(
        self, _: Mock
    ):
        admin = self._create_tapir_data(product_names=["Ernteanteil"])

        with self.assertRaisesMessage(
            JasminSynchronisationException,
            "Folgende Produktgröße wird von Jasmin nicht unterstützt: Ernteanteil",
        ):
            with transaction.atomic():
                JasminSynchronisationService.synchronise_everything(user=admin)

    def _create_tapir_data(self, product_names: list[str]):
        period = GrowingPeriodFactory.create(start_date=datetime.date(2030, 1, 1))
        product_type = ProductTypeFactory.create(
            name="Ernteanteil", delivery_cycle=WEEKLY[0]
        )
        pickup_location = PickupLocationFactory.create(name="Abholort Nord")
        PickupLocationOpeningTime.objects.create(
            pickup_location=pickup_location,
            day_of_week=3,
            open_time=datetime.time(hour=14),
            close_time=datetime.time(hour=18),
        )
        for product_name in product_names:
            product = ProductFactory.create(type=product_type, name=product_name)
            ProductPriceFactory.create(product=product, valid_from=period.start_date)
            member = MemberFactory.create()
            MemberPickupLocationFactory.create(
                member=member,
                pickup_location=pickup_location,
                valid_from=period.start_date,
            )
            SubscriptionFactory.create(member=member, period=period, product=product)
        return MemberFactory.create(is_superuser=True)

    @staticmethod
    def _count_jasmin_objects() -> dict[str, int]:
        return {
            model.__name__: model.objects.count()
            for model in [
                DeliveryStation,
                DeliveryStationDay,
                ShareType,
                ShareTypeVariation,
                ShareTypeVariationGrossPrice,
                ShareImportBatch,
            ]
        }
