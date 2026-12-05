from decimal import Decimal, ROUND_CEILING


class PriceRoundingService:
    HALF_EURO = Decimal("0.50")

    @classmethod
    def round_up_to_half_euro(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        if value <= 0:
            return value.quantize(Decimal("0.01"))
        return (
            (value / cls.HALF_EURO).to_integral_value(rounding=ROUND_CEILING)
            * cls.HALF_EURO
        ).quantize(Decimal("0.01"))
