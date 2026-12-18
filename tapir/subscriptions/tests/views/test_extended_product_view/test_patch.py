from unittest.mock import patch, Mock

from django.urls import reverse

from tapir.bidding_round.config import (
    BIDDING_ROUND_STATUS_ACTIVE,
    BIDDING_ROUND_STATUS_CONFIGURATION,
)
from tapir.bidding_round.tests.factories import BiddingRoundFactory
from tapir.subscriptions.services.product_updater import ProductUpdater
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductFactory,
    ProductPriceFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestExtendedProductViewPatch(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_patch_loggedInAsNormalUser_returns403(self):
        member = MemberFactory.create()
        self.client.force_login(member)
        product = ProductFactory.create()

        url = reverse("subscriptions:extended_product")
        response = self.client.patch(f"{url}?product_id={product.id}")

        self.assertStatusCode(response, 403)

    @patch.object(ProductUpdater, "update_product", autospec=True)
    def test_patch_default_callsProductUpdated(self, mock_update_product: Mock):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()

        data = {
            "id": product.id,
            "name": product.name,
            "deleted": product.deleted,
            "base": product.base,
            "price": 0,
            "size": 0,
            "basket_size_equivalences": [],
            "description_in_bestellwizard": "test description",
            "url_of_image_in_bestellwizard": "https://test.url.com",
            "capacity": 123,
            "min_coop_shares": 2,
            "hidden_in_bestell_wizard": True,
            "solidarity_choices": "-10,0,10",
        }

        url = reverse("subscriptions:extended_product")
        response = self.client.patch(
            f"{url}?product_id={product.id}",
            data=data,
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)

        mock_update_product.assert_called_once()
        serializer = mock_update_product.call_args.args[-1]
        self.assertEqual("-10,0,10", serializer.validated_data["solidarity_choices"])

    @patch.object(ProductUpdater, "update_product", autospec=True)
    def test_patch_invalidSolidarityChoices_returns400(self, mock_update_product: Mock):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()
        url = reverse("subscriptions:extended_product")

        for solidarity_choices in ["abc", "-10,nan", "inf"]:
            with self.subTest(solidarity_choices=solidarity_choices):
                data = {
                    "id": product.id,
                    "name": product.name,
                    "deleted": product.deleted,
                    "base": product.base,
                    "price": 0,
                    "size": 0,
                    "basket_size_equivalences": [],
                    "description_in_bestellwizard": "test description",
                    "url_of_image_in_bestellwizard": "https://test.url.com",
                    "capacity": 123,
                    "min_coop_shares": 2,
                    "hidden_in_bestell_wizard": True,
                    "solidarity_choices": solidarity_choices,
                }

                response = self.client.patch(
                    f"{url}?product_id={product.id}",
                    data=data,
                    content_type="application/json",
                )

                self.assertStatusCode(response, 400)

        mock_update_product.assert_not_called()

    @patch.object(ProductUpdater, "update_product", autospec=True)
    def test_patch_nameUsedByOtherProduct_returns400(self, mock_update_product: Mock):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()
        other_product = ProductFactory.create()

        data = {
            "id": product.id,
            "name": other_product.name,
            "deleted": product.deleted,
            "base": product.base,
            "price": 0,
            "size": 0,
            "basket_size_equivalences": [],
            "description_in_bestellwizard": "test description",
            "url_of_image_in_bestellwizard": "https://test.url.com",
            "capacity": 123,
            "min_coop_shares": 2,
            "hidden_in_bestell_wizard": True,
            "solidarity_choices": "-10,0,10",
        }

        url = reverse("subscriptions:extended_product")
        response = self.client.patch(
            f"{url}?product_id={product.id}",
            data=data,
            content_type="application/json",
        )

        self.assertStatusCode(response, 400)
        self.assertIn(other_product.name, response.json())
        mock_update_product.assert_not_called()

    def test_patch_default_solidarityChoicesSaved(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create(
            solidarity_choices="", description_in_bestellwizard=""
        )
        growing_period = GrowingPeriodFactory.create()

        data = {
            "id": product.id,
            "name": product.name,
            "deleted": product.deleted,
            "base": product.base,
            "price": 10,
            "size": 1,
            "basket_size_equivalences": [],
            "growing_period_id": growing_period.id,
            "description_in_bestellwizard": "",
            "url_of_image_in_bestellwizard": "https://test.url.com",
            "capacity": 123,
            "min_coop_shares": 2,
            "hidden_in_bestell_wizard": False,
            "solidarity_choices": "-10,0,10",
        }

        url = reverse("subscriptions:extended_product")
        response = self.client.patch(
            f"{url}?product_id={product.id}",
            data=data,
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        product.refresh_from_db()
        self.assertEqual("-10,0,10", product.solidarity_choices)
        self.assertEqual("", product.description_in_bestellwizard)

    def _get_patch_data(
        self, product, growing_period, price: float, size: float
    ) -> dict:
        return {
            "id": product.id,
            "name": product.name,
            "deleted": product.deleted,
            "base": product.base,
            "price": price,
            "size": size,
            "basket_size_equivalences": [],
            "growing_period_id": growing_period.id,
            "description_in_bestellwizard": "test description",
            "url_of_image_in_bestellwizard": "https://test.url.com",
            "capacity": 123,
            "min_coop_shares": 2,
            "hidden_in_bestell_wizard": True,
            "solidarity_choices": "-10,0,10",
        }

    def _create_active_round(self, product, growing_period):
        return BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=product.type,
            status=BIDDING_ROUND_STATUS_ACTIVE,
        )

    @patch.object(ProductUpdater, "update_product", autospec=True)
    def test_patch_activeRoundChangesPrice_returns400(self, mock_update_product: Mock):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        ProductPriceFactory.create(product=product, price=10, size=1)
        self._create_active_round(product, growing_period)

        url = reverse("subscriptions:extended_product")
        response = self.client.patch(
            f"{url}?product_id={product.id}",
            data=self._get_patch_data(product, growing_period, price=11, size=1),
            content_type="application/json",
        )

        self.assertStatusCode(response, 400)
        self.assertIn("Beitragsrunde", response.json())
        mock_update_product.assert_not_called()

    @patch.object(ProductUpdater, "update_product", autospec=True)
    def test_patch_activeRoundKeepsPrice_callsProductUpdated(
        self, mock_update_product: Mock
    ):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        ProductPriceFactory.create(product=product, price=10, size=1)
        self._create_active_round(product, growing_period)

        url = reverse("subscriptions:extended_product")
        response = self.client.patch(
            f"{url}?product_id={product.id}",
            data=self._get_patch_data(product, growing_period, price=10, size=1),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        mock_update_product.assert_called_once()

    @patch.object(ProductUpdater, "update_product", autospec=True)
    def test_patch_activeRoundChangesSize_callsProductUpdated(
        self, mock_update_product: Mock
    ):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        ProductPriceFactory.create(product=product, price=10, size=1)
        self._create_active_round(product, growing_period)

        url = reverse("subscriptions:extended_product")
        response = self.client.patch(
            f"{url}?product_id={product.id}",
            data=self._get_patch_data(product, growing_period, price=10, size=2),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        mock_update_product.assert_called_once()

    @patch.object(ProductUpdater, "update_product", autospec=True)
    def test_patch_activeRoundForOtherProductType_callsProductUpdated(
        self, mock_update_product: Mock
    ):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        ProductPriceFactory.create(product=product, price=10, size=1)
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=ProductTypeFactory.create(),
            status=BIDDING_ROUND_STATUS_ACTIVE,
        )

        url = reverse("subscriptions:extended_product")
        response = self.client.patch(
            f"{url}?product_id={product.id}",
            data=self._get_patch_data(product, growing_period, price=11, size=2),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        mock_update_product.assert_called_once()

    @patch.object(ProductUpdater, "update_product", autospec=True)
    def test_patch_roundInConfigurationStatus_callsProductUpdated(
        self, mock_update_product: Mock
    ):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        ProductPriceFactory.create(product=product, price=10, size=1)
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=product.type,
            status=BIDDING_ROUND_STATUS_CONFIGURATION,
        )

        url = reverse("subscriptions:extended_product")
        response = self.client.patch(
            f"{url}?product_id={product.id}",
            data=self._get_patch_data(product, growing_period, price=11, size=2),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        mock_update_product.assert_called_once()
