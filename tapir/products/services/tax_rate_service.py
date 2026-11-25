import datetime

from tapir.invoice.services.tax_rate_validator import (
    to_percent,
    to_tax_rate_fraction,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import ProductType, TaxRate


class TaxRateService:
    @classmethod
    def get_tax_rate(
        cls, product_type: ProductType, at_date: datetime.date, cache: dict
    ):
        tax_rates = TapirCache.get_product_type_tax_rates(
            product_type=product_type, cache=cache
        )
        tax_rates = list(tax_rates)
        tax_rates.sort(key=lambda x: x.valid_from, reverse=True)

        for tax_rate in tax_rates:
            if tax_rate.valid_from <= at_date:
                return tax_rate.tax_rate

        return 0.19

    @classmethod
    def get_tax_rate_percent(
        cls, product_type: ProductType, at_date: datetime.date, cache: dict
    ) -> float:
        return float(to_percent(cls.get_tax_rate(product_type, at_date, cache)))

    @classmethod
    def create_or_update_default_tax_rate(
        cls,
        product_type_id: str,
        tax_rate_percent: float,
        tax_rate_change_date: datetime.date,
    ):
        fraction = to_tax_rate_fraction(tax_rate_percent)

        TaxRate.objects.filter(
            product_type_id=product_type_id, valid_from__gte=tax_rate_change_date
        ).delete()

        TaxRate.objects.create(
            product_type_id=product_type_id,
            tax_rate=fraction,
            valid_from=tax_rate_change_date,
        )
