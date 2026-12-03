from django.core.exceptions import ValidationError

from tapir.payments.services.payment_parameter_validator import (
    PaymentParameterValidator,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestValidateIban(TapirUnitTest):
    def test_validateIban_empty_noError(self):
        PaymentParameterValidator.validate_iban("")

    def test_validateIban_validWithSpaces_noError(self):
        PaymentParameterValidator.validate_iban("DE89 3704 0044 0532 0130 00")

    def test_validateIban_invalidChecksum_raisesValidationError(self):
        with self.assertRaisesMessage(ValidationError, "Ungültige IBAN."):
            PaymentParameterValidator.validate_iban("DE00370400440532013000")
