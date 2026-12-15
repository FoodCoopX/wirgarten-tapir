import inspect

import weasyprint
from django.template.loader import render_to_string
from weasyprint.formatting_structure import boxes

from tapir.generic_exports.services.tapir_url_fetcher import TapirUrlFetcher
from tapir.invoice.services.invoice_pdf_renderer import (
    INVOICE_PDF_TEMPLATE_NAME,
    InvoicePdfRenderer,
)

PX_PER_MM = 96 / 25.4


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
