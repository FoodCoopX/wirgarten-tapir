from django.urls import reverse
from rest_framework import status

from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductCapacityFactory,
    ProductFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestAvailableProductTypesView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)
        self.client.force_login(MemberFactory.create(is_superuser=True, is_staff=True))

    def test_get_productTypeConnectedWithZeroCapacity_returnsIt(self):
        growing_period = GrowingPeriodFactory.create()
        product_type = ProductTypeFactory.create()
        ProductCapacityFactory.create(
            period=growing_period, product_type=product_type, capacity=0
        )
        ProductFactory.create(type=product_type)

        response = self.client.get(
            reverse("bidding_rounds:available_product_types"),
            {"growing_period_id": growing_period.id},
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual([product_type.id], [entry["id"] for entry in response.data])

    def test_get_productTypeWithoutCapacityRow_returnsEmptyList(self):
        growing_period = GrowingPeriodFactory.create()
        ProductTypeFactory.create()

        response = self.client.get(
            reverse("bidding_rounds:available_product_types"),
            {"growing_period_id": growing_period.id},
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual([], response.data)
