from django.urls import reverse

from tapir.bidding_round.config import (
    BIDDING_ROUND_STATUS_ACTIVE,
    BIDDING_ROUND_STATUS_CONFIGURATION,
)
from tapir.bidding_round.tests.factories import BiddingRoundFactory
from tapir.configuration.models import TapirParameter
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.pickup_locations.config import PICKING_MODE_BASKET
from tapir.pickup_locations.models import ProductBasketSizeEquivalence
from tapir.wirgarten.constants import CUSTOM_CYCLE
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.service.products import get_next_product_price_change_date
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductFactory,
    ProductPriceFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestExtendedProductViewGet(TapirIntegrationTest):
    maxDiff = 2000

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_get_loggedInAsNormalUser_returns403(self):
        member = MemberFactory.create()
        self.client.force_login(member)
        product = ProductFactory.create()

        url = reverse("subscriptions:extended_product")
        response = self.client.get(f"{url}?product_id={product.id}")

        self.assertStatusCode(response, 403)

    def test_get_productWithoutPriceObjectOrEquivalences_returnsCorrectData(self):
        member = MemberFactory.create(is_superuser=True)
        TapirParameter.objects.filter(key=ParameterKeys.PICKING_MODE).update(
            value=PICKING_MODE_BASKET
        )
        self.client.force_login(member)
        product = ProductFactory.create(
            name="test product name",
            deleted=False,
            base=True,
            capacity=100,
            min_coop_shares=2,
        )

        url = reverse("subscriptions:extended_product")
        response = self.client.get(f"{url}?product_id={product.id}")

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertEqual(
            {
                "id": product.id,
                "name": "test product name",
                "deleted": False,
                "base": True,
                "picking_mode": PICKING_MODE_BASKET,
                "basket_size_equivalences": [
                    {"basket_size_name": "kleine Kiste", "quantity": 0},
                    {"basket_size_name": "normale Kiste", "quantity": 0},
                ],
                "price": 0.0,
                "size": 0.0,
                "description_in_bestellwizard": "",
                "url_of_image_in_bestellwizard": "",
                "capacity": 100,
                "min_coop_shares": 2,
                "show_min_coop_shares": True,
                "price_locked": False,
                "price_per_delivery": False,
                "hidden_in_bestell_wizard": False,
                "solidarity_choices": "",
            },
            response_content,
        )

    def test_get_organisationLegalStatusIsNotCooperative_showMinCoopSharesIsFalse(
        self,
    ):
        member = MemberFactory.create(is_superuser=True)
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self.client.force_login(member)
        product = ProductFactory.create(min_coop_shares=2)

        url = reverse("subscriptions:extended_product")
        response = self.client.get(f"{url}?product_id={product.id}")

        self.assertStatusCode(response, 200)
        self.assertFalse(response.json()["show_min_coop_shares"])

    def test_get_default_returnsCorrectData(self):
        member = MemberFactory.create(is_superuser=True)
        TapirParameter.objects.filter(key=ParameterKeys.PICKING_MODE).update(
            value=PICKING_MODE_BASKET
        )
        self.client.force_login(member)
        product = ProductFactory.create(
            name="test product name",
            deleted=False,
            base=True,
            description_in_bestellwizard="test description",
            url_of_image_in_bestellwizard="test url",
            capacity=234,
            min_coop_shares=7,
            type__delivery_cycle=CUSTOM_CYCLE[0],
            hidden_in_bestell_wizard=True,
            solidarity_choices="-10,0,10",
        )
        ProductPriceFactory.create(product=product, price=15.2, size=1.3)
        ProductBasketSizeEquivalence.objects.create(
            basket_size_name="kleine Kiste", quantity=2, product=product
        )
        ProductBasketSizeEquivalence.objects.create(
            basket_size_name="normale Kiste", quantity=3, product=product
        )

        url = reverse("subscriptions:extended_product")
        response = self.client.get(f"{url}?product_id={product.id}")

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertEqual(
            {
                "id": product.id,
                "name": "test product name",
                "deleted": False,
                "base": True,
                "picking_mode": PICKING_MODE_BASKET,
                "basket_size_equivalences": [
                    {"basket_size_name": "kleine Kiste", "quantity": 2},
                    {"basket_size_name": "normale Kiste", "quantity": 3},
                ],
                "price": 15.2,
                "size": 1.3,
                "description_in_bestellwizard": "test description",
                "url_of_image_in_bestellwizard": "test url",
                "capacity": 234,
                "min_coop_shares": 7,
                "show_min_coop_shares": True,
                "price_locked": False,
                "price_per_delivery": True,
                "hidden_in_bestell_wizard": True,
                "solidarity_choices": "-10,0,10",
            },
            response_content,
        )

    def test_get_activeRoundForProductTypeAndPeriod_returnsPriceLockedAndPeriodPrice(
        self,
    ):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        ProductPriceFactory.create(product=product, price=10, size=1)
        ProductPriceFactory.create(
            product=product,
            price=20,
            size=2,
            valid_from=get_next_product_price_change_date(growing_period.id),
        )
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=product.type,
            status=BIDDING_ROUND_STATUS_ACTIVE,
        )

        url = reverse("subscriptions:extended_product")
        response = self.client.get(
            f"{url}?product_id={product.id}" f"&growing_period_id={growing_period.id}"
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(response_content["price_locked"])
        self.assertEqual(20.0, response_content["price"])
        self.assertEqual(2.0, response_content["size"])

    def test_get_activeRoundForOtherProductType_returnsPriceLockedFalse(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=ProductTypeFactory.create(),
            status=BIDDING_ROUND_STATUS_ACTIVE,
        )

        url = reverse("subscriptions:extended_product")
        response = self.client.get(
            f"{url}?product_id={product.id}" f"&growing_period_id={growing_period.id}"
        )

        self.assertStatusCode(response, 200)
        self.assertFalse(response.json()["price_locked"])

    def test_get_roundInConfigurationStatus_returnsPriceLockedFalse(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        product = ProductFactory.create()
        growing_period = GrowingPeriodFactory.create()
        BiddingRoundFactory.create(
            growing_period=growing_period,
            product_type=product.type,
            status=BIDDING_ROUND_STATUS_CONFIGURATION,
        )

        url = reverse("subscriptions:extended_product")
        response = self.client.get(
            f"{url}?product_id={product.id}" f"&growing_period_id={growing_period.id}"
        )

        self.assertStatusCode(response, 200)
        self.assertFalse(response.json()["price_locked"])
