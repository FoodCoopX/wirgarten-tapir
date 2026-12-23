import datetime
from decimal import Decimal

import factory

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_ITEM_KIND_PRODUCT,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_CREATED,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.wirgarten.tests.factories import MemberFactory

INVOICE_DATE = datetime.date(year=2026, month=1, day=1)
PERIOD_START = datetime.date(year=2026, month=1, day=1)
PERIOD_END = datetime.date(year=2026, month=1, day=28)


class InvoiceFactory(factory.django.DjangoModelFactory[Invoice]):
    class Meta:
        model = Invoice

    member = factory.SubFactory(MemberFactory)
    purpose = INVOICE_PURPOSE_PRODUCT_CONTRACTS
    document_type = INVOICE_DOCUMENT_TYPE_INVOICE
    period_start = PERIOD_START
    period_end = PERIOD_END
    invoice_date = INVOICE_DATE
    number = "RE-20260001"
    status = INVOICE_STATUS_CREATED


class InvoiceItemFactory(factory.django.DjangoModelFactory[InvoiceItem]):
    class Meta:
        model = InvoiceItem

    invoice = factory.SubFactory(InvoiceFactory)
    product_name = "Ernteanteile"
    period_text = "01.01.2026 – 31.01.2026"
    kind = INVOICE_ITEM_KIND_PRODUCT
    quantity = Decimal("1.00")
    unit_price_net = Decimal("100.00")
    tax_rate = Decimal("7.00")
    amount_net = Decimal("100.00")
    amount_gross = Decimal("107.00")


def create_invoice_with_item(first_name="Willie", item_count=1):
    invoice = InvoiceFactory.create(
        member=MemberFactory.create(
            first_name=first_name,
            last_name="Test",
            street="Teststraße 1",
            postcode="12345",
            city="Teststadt",
        ),
    )
    item = InvoiceItemFactory.create(invoice=invoice)
    for _ in range(item_count - 1):
        InvoiceItemFactory.create(invoice=invoice)
    return invoice, item
