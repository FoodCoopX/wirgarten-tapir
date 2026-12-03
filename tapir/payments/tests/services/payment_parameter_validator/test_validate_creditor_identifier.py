from django.core.exceptions import ValidationError

from tapir.payments.services.payment_parameter_validator import (
    PaymentParameterValidator,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestValidateCreditorIdentifier(TapirUnitTest):
    def test_validateCreditorIdentifier_empty_noError(self):
        PaymentParameterValidator.validate_creditor_identifier("")

    def test_validateCreditorIdentifier_valid_noError(self):
        PaymentParameterValidator.validate_creditor_identifier("DE98ZZZ09999999999")

    def test_validateCreditorIdentifier_invalid_raisesValidationError(self):
        for creditor_identifier in [
            "DE98 ZZZ 09999999999",
            "TEST-IDENTIFIER",
            "DE98ZZ",
        ]:
            with self.subTest(creditor_identifier=creditor_identifier):
                with self.assertRaisesMessage(
                    ValidationError,
                    f"Ungültige Gläubiger-Identifikationsnummer: '{creditor_identifier}'. "
                    f"Erwartet wird z.B. 'DE98ZZZ09999999999', ohne Leerzeichen.",
                ):
                    PaymentParameterValidator.validate_creditor_identifier(
                        creditor_identifier
                    )
