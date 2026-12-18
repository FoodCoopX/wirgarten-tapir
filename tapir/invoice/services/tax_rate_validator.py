from decimal import Decimal

from django.core.exceptions import ValidationError

INVALID_PERCENT_MESSAGE = (
    "Der Steuersatz muss eine Prozentzahl zwischen 0 und 100 sein."
)


def validate_tax_rate_percent(value) -> Decimal:
    """A percentage is valid when it is a finite number between 0 and 100.

    Deliberately no tax-law plausibility check: 5.5, 7, 7.8, 10 and 19 are all valid, and so is
    0. The caller decides which rates make sense.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValidationError(INVALID_PERCENT_MESSAGE)

    try:
        number = Decimal(str(value))
    except Exception:
        raise ValidationError(INVALID_PERCENT_MESSAGE)

    if not number.is_finite() or not Decimal(0) <= number <= Decimal(100):
        raise ValidationError(INVALID_PERCENT_MESSAGE)

    return number


def is_valid_percent(value) -> bool:
    try:
        validate_tax_rate_percent(value)
        return True
    except ValidationError:
        return False


def to_tax_rate_fraction(value) -> float:
    """Convert a percentage to the fraction that ``TaxRate.tax_rate`` stores."""
    return float(validate_tax_rate_percent(value) / Decimal(100))


def to_percent(tax_rate_fraction) -> Decimal:
    return (Decimal(str(tax_rate_fraction)) * Decimal(100)).quantize(Decimal("0.01"))
