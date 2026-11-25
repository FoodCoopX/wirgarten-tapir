import datetime

from django.urls import reverse

from tapir.wirgarten.models import ProductType, TaxRate
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductCapacityFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestExtendedProductTypeApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

        cls.growing_period = GrowingPeriodFactory.create()
        cls.product_type = ProductTypeFactory.create(
            name="Taxed product type",
            tax_category="TAX_RATE",
            icon_link="",
            contract_link="",
        )
        ProductCapacityFactory.create(
            product_type=cls.product_type,
            period=cls.growing_period,
            capacity=100,
        )
        TaxRate.objects.create(
            product_type=cls.product_type,
            tax_rate=0.07,
            valid_from=datetime.date.today(),
        )

        cls.out_of_scope_product_type = ProductTypeFactory.create(
            name="Out of scope product type",
            tax_category="O",
            icon_link="",
            contract_link="",
        )
        ProductCapacityFactory.create(
            product_type=cls.out_of_scope_product_type,
            period=cls.growing_period,
            capacity=100,
        )

    def _get_response(self, product_type):
        return self.client.get(
            reverse("products:extended_product_type"),
            {
                "product_type_id": product_type.id,
                "growing_period_id": self.growing_period.id,
            },
        )

    def _build_payload(self, response):
        extended_product_type = response.json()["extended_product_type"]
        for field in ("notice_period_duration", "notice_period_unit"):
            if extended_product_type.get(field) is None:
                extended_product_type.pop(field)
        return {
            "growing_period_id": self.growing_period.id,
            "extended_product_type": extended_product_type,
        }

    def test_get_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self._get_response(self.product_type)

        self.assertStatusCode(response, 403)

    def test_get_loggedInAsAdmin_returnsTaxRatePercent(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get_response(self.product_type)

        self.assertStatusCode(response, 200)
        self.assertEqual(
            7.0, response.json()["extended_product_type"]["tax_rate_percent"]
        )

    def test_get_productCategoryO_returnsNullTaxRatePercent(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get_response(self.out_of_scope_product_type)

        self.assertStatusCode(response, 200)
        self.assertIsNone(response.json()["extended_product_type"]["tax_rate_percent"])

    def test_post_invalidTaxRatePercent_returnsOrderNotConfirmed(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        payload = self._build_payload(self._get_response(self.product_type))
        payload["extended_product_type"]["name"] = "New product type"
        payload["extended_product_type"]["tax_rate_percent"] = 150

        response = self.client.post(
            reverse("products:extended_product_type"),
            payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assertFalse(response.json()["order_confirmed"])

    def test_post_validTaxRatePercent_createsProductType(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        payload = self._build_payload(self._get_response(self.product_type))
        payload["extended_product_type"]["name"] = "New product type"
        payload["extended_product_type"]["tax_rate_percent"] = 7.8

        response = self.client.post(
            reverse("products:extended_product_type"),
            payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assertTrue(response.json()["order_confirmed"])
        product_type = ProductType.objects.get(name="New product type")
        self.assertEqual("TAX_RATE", product_type.tax_category)
        self.assertTrue(TaxRate.objects.filter(product_type=product_type).exists())

    def test_patch_invalidTaxRatePercent_returnsOrderNotConfirmed(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        payload = self._build_payload(self._get_response(self.product_type))
        payload["product_type_id"] = self.product_type.id
        payload["extended_product_type"]["tax_rate_percent"] = 150

        response = self.client.patch(
            reverse("products:extended_product_type"),
            payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assertFalse(response.json()["order_confirmed"])

    def test_patch_validTaxRatePercent_updatesProductType(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        payload = self._build_payload(self._get_response(self.product_type))
        payload["product_type_id"] = self.product_type.id
        payload["extended_product_type"]["name"] = "Renamed product type"
        payload["extended_product_type"]["tax_rate_percent"] = 7.8

        response = self.client.patch(
            reverse("products:extended_product_type"),
            payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assertTrue(response.json()["order_confirmed"])
        self.product_type.refresh_from_db()
        self.assertEqual("Renamed product type", self.product_type.name)
        self.assertTrue(
            TaxRate.objects.filter(
                product_type=self.product_type, tax_rate=0.078
            ).exists()
        )
