import datetime
from decimal import Decimal
from unittest.mock import patch, Mock

from apps.commissioning.models import (
    ShareType,
    ShareTypeVariation,
    ShareTypeVariationGrossPrice,
)
from apps.commissioning.models.choices import (
    DeliveryCycleOptions,
    ShareOptions,
    ShareTypeVariationSizeOptions,
)

from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
)
from tapir.jasmin_integration.jasmin_api_client import JasminApiClient
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(KeycloakUserManager, "get_user_roles", autospec=True, return_value=[])
class TestSynchroniseVariationPrices(TapirIntegrationTest):
    FIRST_WINDOW = {
        "valid_from": datetime.date(2030, 1, 7),
        "valid_until": datetime.date(2030, 2, 24),
        "price_per_delivery": Decimal("12.00"),
        "tax_rate": Decimal("7.00"),
    }
    SECOND_WINDOW = {
        "valid_from": datetime.date(2030, 2, 25),
        "valid_until": None,
        "price_per_delivery": Decimal("24.00"),
        "tax_rate": Decimal("7.00"),
    }

    def test_synchroniseVariationPrices_noPriceInJasmin_createsAllWindows(
        self, _: Mock
    ):
        jasmin_product = self._create_jasmin_product()

        self._synchronise(
            jasmin_product=jasmin_product,
            price_windows=[self.FIRST_WINDOW, self.SECOND_WINDOW],
        )

        self.assertEqual(
            [self.FIRST_WINDOW, self.SECOND_WINDOW], self._get_jasmin_windows()
        )

    def test_synchroniseVariationPrices_priceWithSameStart_updatesItAndKeepsTheOfficesValues(
        self, _: Mock
    ):
        jasmin_product = self._create_jasmin_product()
        existing_price = ShareTypeVariationGrossPrice.objects.create(
            share_type_variation=jasmin_product,
            valid_from=datetime.date(2030, 1, 7),
            price_per_delivery=Decimal("10.00"),
            tax_rate=Decimal("19.00"),
            price_sum_articles=Decimal("11.50"),
        )

        self._synchronise(
            jasmin_product=jasmin_product,
            price_windows=[self.FIRST_WINDOW, self.SECOND_WINDOW],
        )

        self.assertEqual(
            [self.FIRST_WINDOW, self.SECOND_WINDOW], self._get_jasmin_windows()
        )
        existing_price.refresh_from_db()
        self.assertEqual(Decimal("11.50"), existing_price.price_sum_articles)

    def test_synchroniseVariationPrices_priceWithOtherStart_replacesIt(self, _: Mock):
        jasmin_product = self._create_jasmin_product()
        ShareTypeVariationGrossPrice.objects.create(
            share_type_variation=jasmin_product,
            valid_from=datetime.date(2030, 1, 7),
            valid_until=datetime.date(2030, 1, 13),
            price_per_delivery=Decimal("12.00"),
            tax_rate=Decimal("7.00"),
        )
        ShareTypeVariationGrossPrice.objects.create(
            share_type_variation=jasmin_product,
            valid_from=datetime.date(2030, 1, 14),
            price_per_delivery=Decimal("30.00"),
            tax_rate=Decimal("7.00"),
        )

        self._synchronise(
            jasmin_product=jasmin_product,
            price_windows=[self.FIRST_WINDOW, self.SECOND_WINDOW],
        )

        self.assertEqual(
            [self.FIRST_WINDOW, self.SECOND_WINDOW], self._get_jasmin_windows()
        )

    @staticmethod
    def _create_jasmin_product() -> ShareTypeVariation:
        share_type = ShareType.objects.create(
            name="Ernteanteil",
            short_name="Ernteanteil",
            delivery_cycle=DeliveryCycleOptions.WEEKLY,
            share_option=ShareOptions.HARVEST_SHARE,
            valid_from=datetime.date(2030, 1, 7),
        )
        return ShareTypeVariation.objects.create(
            share_type=share_type,
            variation_type=ShareTypeVariation.VariationType.PHYSICAL,
            size=ShareTypeVariationSizeOptions.M,
            description="M-Ernteanteil",
            valid_from=datetime.date(2030, 1, 7),
        )

    @staticmethod
    def _synchronise(jasmin_product: ShareTypeVariation, price_windows: list[dict]):
        JasminSynchronisationService.synchronise_variation_prices(
            api=JasminApiClient(user=MemberFactory.create(is_superuser=True)),
            jasmin_product=jasmin_product,
            price_windows=price_windows,
        )

    @staticmethod
    def _get_jasmin_windows() -> list[dict]:
        return list(
            ShareTypeVariationGrossPrice.objects.order_by("valid_from").values(
                "valid_from", "valid_until", "price_per_delivery", "tax_rate"
            )
        )
