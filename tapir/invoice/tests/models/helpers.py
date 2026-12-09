import datetime

from tapir.invoice.config import INVOICE_PURPOSE_PRODUCT_CONTRACTS
from tapir.invoice.models import Invoice


def build_invoice(member, **kwargs):
    defaults = {
        "purpose": INVOICE_PURPOSE_PRODUCT_CONTRACTS,
        "period_start": datetime.date(year=2026, month=1, day=1),
        "period_end": datetime.date(year=2026, month=1, day=31),
        "invoice_date": datetime.date(year=2026, month=1, day=1),
    }
    defaults.update(kwargs)
    return Invoice.objects.create(member=member, **defaults)
