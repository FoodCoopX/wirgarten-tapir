from django.core.exceptions import ValidationError


class InvoiceNumberPatternValidator:
    TOKEN_YEAR = "YEAR"
    TOKEN_MONTH = "MONTH"
    TOKEN_DAY = "DAY"
    TOKEN_INVOICE_NUMBER = "INVOICE_NUMBER"

    ALL_TOKENS = [TOKEN_YEAR, TOKEN_MONTH, TOKEN_DAY, TOKEN_INVOICE_NUMBER]
    MAX_PATTERN_LENGTH = 48

    @classmethod
    def get_token_with_braces(cls, token: str) -> str:
        return "{" + token + "}"

    @classmethod
    def validate_pattern(cls, pattern: str):
        if cls.get_token_with_braces(cls.TOKEN_INVOICE_NUMBER) not in pattern:
            raise ValidationError(
                f"Das Muster muss {cls.get_token_with_braces(cls.TOKEN_INVOICE_NUMBER)} "
                "enthalten, sonst werden Nummern doppelt vergeben."
            )
