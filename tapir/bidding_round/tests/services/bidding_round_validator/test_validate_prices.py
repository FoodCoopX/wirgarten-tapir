from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.bidding_round.services.bidding_round_validator import BiddingRoundValidator
from tapir.bidding_round.services.round_config import RoundPriceInput
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import ProductFactory, ProductTypeFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestValidatePrices(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    @staticmethod
    def _price(product_id: str, **overrides: object) -> RoundPriceInput:
        values = {
            "product_id": product_id,
            "reference_value": Decimal("90.00"),
            "min_amount": Decimal("70.00"),
            "size": Decimal("1"),
        }
        values.update(overrides)
        return RoundPriceInput(**values)

    def test_validatePrices_withoutPrices_raisesValidationError(self):
        with self.assertRaisesMessage(
            ValidationError, "Bitte mindestens ein Produkt mit Preis konfigurieren."
        ):
            BiddingRoundValidator.validate_prices(
                [], product_type_id=ProductTypeFactory.create().id
            )

    def test_validatePrices_withoutPricesAndAllowEmpty_returnsNone(self):
        self.assertIsNone(
            BiddingRoundValidator.validate_prices(
                [],
                product_type_id=ProductTypeFactory.create().id,
                allow_empty=True,
            )
        )

    def test_validatePrices_default_returnsNone(self):
        product = ProductFactory.create()

        self.assertIsNone(
            BiddingRoundValidator.validate_prices(
                [self._price(product.id)], product_type_id=product.type_id
            )
        )

    def test_validatePrices_withoutProduct_raisesValidationError(self):
        with self.assertRaisesMessage(
            ValidationError, "Für jeden Preis muss ein Produkt angegeben werden."
        ):
            BiddingRoundValidator.validate_prices(
                [self._price("")], product_type_id=ProductTypeFactory.create().id
            )

    def test_validatePrices_productOfAnotherProductType_raisesValidationError(self):
        product = ProductFactory.create()

        with self.assertRaisesMessage(
            ValidationError,
            "Das gewählte Produkt gehört nicht zum Produktanteil der Beitragsrunde.",
        ):
            BiddingRoundValidator.validate_prices(
                [self._price(product.id)],
                product_type_id=ProductTypeFactory.create().id,
            )

    def test_validatePrices_negativeReferenceValue_raisesValidationError(self):
        product = ProductFactory.create()

        with self.assertRaisesMessage(
            ValidationError, "Der Richtwert darf nicht negativ sein."
        ):
            BiddingRoundValidator.validate_prices(
                [self._price(product.id, reference_value=Decimal("-1"))],
                product_type_id=product.type_id,
            )

    def test_validatePrices_negativeMinimumAmount_raisesValidationError(self):
        product = ProductFactory.create()

        with self.assertRaisesMessage(
            ValidationError, "Der Mindestbetrag darf nicht negativ sein."
        ):
            BiddingRoundValidator.validate_prices(
                [self._price(product.id, min_amount=Decimal("-1"))],
                product_type_id=product.type_id,
            )

    def test_validatePrices_sizeZero_raisesValidationError(self):
        product = ProductFactory.create()

        with self.assertRaisesMessage(
            ValidationError, "Die Größe muss größer als 0 sein."
        ):
            BiddingRoundValidator.validate_prices(
                [self._price(product.id, size=Decimal("0"))],
                product_type_id=product.type_id,
            )

    def test_validatePrices_minimumAmountAboveReferenceValue_raisesValidationError(
        self,
    ):
        product = ProductFactory.create()

        with self.assertRaisesMessage(
            ValidationError,
            "Der Mindestbetrag darf nicht größer als der Richtwert der Anteilsgröße sein.",
        ):
            BiddingRoundValidator.validate_prices(
                [self._price(product.id, min_amount=Decimal("100.00"))],
                product_type_id=product.type_id,
            )

    def test_validatePrices_minimumAmountWithinReferenceOfSize_returnsNone(self):
        product = ProductFactory.create()

        self.assertIsNone(
            BiddingRoundValidator.validate_prices(
                [
                    self._price(
                        product.id,
                        size=Decimal("2"),
                        min_amount=Decimal("170.00"),
                    )
                ],
                product_type_id=product.type_id,
            )
        )

    def test_validatePrices_minimumAmountAboveReferenceOfSize_raisesValidationError(
        self,
    ):
        product = ProductFactory.create()

        with self.assertRaisesMessage(
            ValidationError,
            "Der Mindestbetrag darf nicht größer als der Richtwert der Anteilsgröße sein.",
        ):
            BiddingRoundValidator.validate_prices(
                [
                    self._price(
                        product.id,
                        size=Decimal("2"),
                        min_amount=Decimal("190.00"),
                    )
                ],
                product_type_id=product.type_id,
            )
