import datetime
import inspect
from decimal import Decimal

import weasyprint
from django.template.loader import render_to_string
from weasyprint.formatting_structure import boxes

from tapir.generic_exports.services.tapir_url_fetcher import TapirUrlFetcher
from tapir.invoice.config import (
    INVOICE_ITEM_KIND_PRODUCT,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_pdf_renderer import (
    INVOICE_PDF_TEMPLATE_NAME,
    InvoicePdfRenderer,
)
from tapir.wirgarten.tests.factories import MemberFactory

PX_PER_MM = 96 / 25.4


def create_invoice_with_item(first_name="Willie", item_count=1):
    invoice = Invoice.objects.create(
        member=MemberFactory.create(
            first_name=first_name,
            last_name="Test",
            street="Teststraße 1",
            postcode="12345",
            city="Teststadt",
        ),
        purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
        period_start=datetime.date(year=2026, month=1, day=1),
        period_end=datetime.date(year=2026, month=1, day=28),
        invoice_date=datetime.date(year=2026, month=1, day=1),
        number="RE-20260001",
    )
    item = InvoiceItem.objects.create(
        invoice=invoice,
        description="Ernteanteile, 01.01.2026 – 31.01.2026",
        kind=INVOICE_ITEM_KIND_PRODUCT,
        quantity=Decimal("1.00"),
        unit_price_net=Decimal("100.00"),
        tax_rate=Decimal("7.00"),
        amount_net=Decimal("100.00"),
        amount_gross=Decimal("107.00"),
    )
    for _ in range(item_count - 1):
        InvoiceItem.objects.create(
            invoice=invoice,
            description="Ernteanteile, 01.01.2026 – 31.01.2026",
            kind=INVOICE_ITEM_KIND_PRODUCT,
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("100.00"),
            tax_rate=Decimal("7.00"),
            amount_net=Decimal("100.00"),
            amount_gross=Decimal("107.00"),
        )
    return invoice, item


def render_invoice_document(invoice, cache, is_preview=False):
    arguments = {"invoice": invoice, "cache": cache}
    if "is_preview" in inspect.signature(InvoicePdfRenderer.build_context).parameters:
        arguments["is_preview"] = is_preview
    context = InvoicePdfRenderer.build_context(**arguments)
    html = render_to_string(INVOICE_PDF_TEMPLATE_NAME, context)
    return weasyprint.HTML(string=html, url_fetcher=TapirUrlFetcher()).render()


def margin_box(page, at_keyword):
    return next(
        (
            box
            for box in page._page_box.children
            if getattr(box, "at_keyword", None) == at_keyword
        ),
        None,
    )


def text_bottom(box):
    return max(
        text.position_y + text.height
        for text in box.descendants()
        if isinstance(text, boxes.TextBox)
    )


def to_mm(pixels):
    return pixels / PX_PER_MM
