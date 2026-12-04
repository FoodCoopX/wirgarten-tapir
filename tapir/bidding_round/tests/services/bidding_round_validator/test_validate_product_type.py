from django.core.exceptions import ValidationError

from tapir.bidding_round.services.bidding_round_validator import BiddingRoundValidator
from tapir.wirgarten.constants import CUSTOM_CYCLE
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import ProductTypeFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestValidateProductType(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_validateProductType_default_returnsNone(self):
        product_type = ProductTypeFactory.create()

        self.assertIsNone(BiddingRoundValidator.validate_product_type(product_type.id))

    def test_validateProductType_customDeliveryCycle_raisesValidationError(self):
        product_type = ProductTypeFactory.create(delivery_cycle=CUSTOM_CYCLE[0])

        with self.assertRaisesMessage(
            ValidationError,
            "Produktanteile mit Preis pro Lieferung können in der Beitragsrunde nicht verwendet werden.",
        ):
            BiddingRoundValidator.validate_product_type(product_type.id)

    def test_validateProductType_unknownProductType_raisesValidationError(self):
        with self.assertRaisesMessage(
            ValidationError, "Der Produktanteil existiert nicht."
        ):
            BiddingRoundValidator.validate_product_type("unknown")
