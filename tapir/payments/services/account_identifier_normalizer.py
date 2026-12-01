class AccountIdentifierNormalizer:
    @classmethod
    def normalize(cls, iban_or_bic: str) -> str:
        return "".join(iban_or_bic.split()).replace("-", "").upper()
