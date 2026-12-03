from django.core.exceptions import ValidationError

from tapir.payments.services.payment_parameter_validator import (
    PaymentParameterValidator,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestValidateBic(TapirUnitTest):
    def test_validateBic_empty_noError(self):
        PaymentParameterValidator.validate_bic("")

    def test_validateBic_valid_noError(self):
        PaymentParameterValidator.validate_bic("GENODEM1GLS")

    def test_validateBic_wrongLength_raisesValidationError(self):
        with self.assertRaisesMessage(
            ValidationError, "BIC-Codes haben entweder 8 oder 11 Stellen."
        ):
            PaymentParameterValidator.validate_bic("GENODEM1G")
