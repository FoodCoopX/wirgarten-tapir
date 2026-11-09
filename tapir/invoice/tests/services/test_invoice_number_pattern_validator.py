from django.core.exceptions import ValidationError

from tapir.invoice.services.invoice_number_pattern_validator import (
    InvoiceNumberPatternValidator,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoiceNumberPatternValidator(TapirIntegrationTest):
    def test_validatePattern_withInvoiceNumberToken_isValid(self):
        InvoiceNumberPatternValidator.validate_pattern(
            "RE-{YEAR}-{MONTH}-{INVOICE_NUMBER}"
        )

    def test_validatePattern_withoutInvoiceNumberToken_raisesValidationError(self):
        with self.assertRaises(ValidationError):
            InvoiceNumberPatternValidator.validate_pattern("RE-{YEAR}-{MONTH}")

    def test_validatePattern_emptyPattern_raisesValidationError(self):
        with self.assertRaises(ValidationError):
            InvoiceNumberPatternValidator.validate_pattern("")
