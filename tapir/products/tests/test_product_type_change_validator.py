from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from tapir.products.services.product_type_change_validator import (
    ProductTypeChangeValidator,
)


class TestProductTypeChangeValidator(SimpleTestCase):
    def test_validateTaxRatePercent_validPercentages_pass(self):
        for value in (0, 7, 7.8, Decimal("19"), 100):
            with self.subTest(value=value):
                ProductTypeChangeValidator.validate_tax_rate_percent(
                    {"tax_category": "TAX_RATE", "tax_rate_percent": value}
                )

    def test_validateTaxRatePercent_invalidPercentages_raise(self):
        for value in (-0.1, 100.1, None):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    ProductTypeChangeValidator.validate_tax_rate_percent(
                        {"tax_category": "TAX_RATE", "tax_rate_percent": value}
                    )

    def test_validateTaxRatePercent_categoryOutOfScope_ignoresTheRate(self):
        ProductTypeChangeValidator.validate_tax_rate_percent(
            {"tax_category": "O", "tax_rate_percent": None}
        )
