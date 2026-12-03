import re

from django.core.exceptions import ValidationError
from localflavor.generic.validators import BICValidator, IBANValidator


class PaymentParameterValidator:
    # Creditor identifier pattern from pain.008.001.08_GBIC_5.xsd
    CREDITOR_IDENTIFIER_PATTERN = re.compile(
        r"[A-Za-z]{2}[0-9]{2}[A-Za-z0-9+?/\-:().,']{4,31}"
    )

    @classmethod
    def validate_iban(cls, iban: str):
        if iban == "":
            return
        IBANValidator()(iban)

    @classmethod
    def validate_bic(cls, bic: str):
        if bic == "":
            return
        BICValidator()(bic)

    @classmethod
    def is_creditor_identifier_valid(cls, creditor_identifier: str) -> bool:
        return (
            cls.CREDITOR_IDENTIFIER_PATTERN.fullmatch(creditor_identifier) is not None
        )

    @classmethod
    def validate_creditor_identifier(cls, creditor_identifier: str):
        if creditor_identifier == "":
            return
        if not cls.is_creditor_identifier_valid(creditor_identifier):
            raise ValidationError(
                f"Ungültige Gläubiger-Identifikationsnummer: '{creditor_identifier}'. "
                f"Erwartet wird z.B. 'DE98ZZZ09999999999', ohne Leerzeichen."
            )
