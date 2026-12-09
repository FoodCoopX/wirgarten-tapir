from weasyprint.formatting_structure import boxes

from tapir.invoice.tests.factories import create_invoice_with_item
from tapir.invoice.tests.services.pdf_layout import (
    margin_box,
    render_invoice_document,
    text_bottom,
    to_mm,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoicePdfPageLayout(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_render_default_footerKeepsTheBottomPrintMargin(self):
        invoice, _ = create_invoice_with_item()

        document = render_invoice_document(invoice=invoice, cache={})

        for page in document.pages:
            margin = margin_box(page, "@bottom-left")
            self.assertIsNotNone(margin)
            self.assertAlmostEqual(
                20.0,
                to_mm(page._page_box.margin_height() - text_bottom(margin)),
                delta=1.5,
            )

    def test_render_multiPage_showsTheFooterOnEveryPage(self):
        invoice, _ = create_invoice_with_item(item_count=30)

        document = render_invoice_document(invoice=invoice, cache={})

        self.assertGreaterEqual(len(document.pages), 2)
        for page in document.pages:
            margin = margin_box(page, "@bottom-left")
            self.assertIsNotNone(margin)
            self.assertTrue(
                any(
                    isinstance(text, boxes.TextBox) and text.text.strip()
                    for text in margin.descendants()
                )
            )

    def test_render_default_addressStartsAtTheDinWindow(self):
        invoice, _ = create_invoice_with_item()

        document = render_invoice_document(invoice=invoice, cache={})

        page = document.pages[0]
        name = next(
            text
            for text in page._page_box.descendants()
            if isinstance(text, boxes.TextBox)
            and invoice.member.first_name in text.text
        )
        self.assertAlmostEqual(20.0, to_mm(name.position_x), delta=1.0)
        self.assertAlmostEqual(45.0, to_mm(name.position_y), delta=2.0)

    def test_render_default_contentAreaStopsAboveTheFooter(self):
        invoice, _ = create_invoice_with_item()

        document = render_invoice_document(invoice=invoice, cache={})

        self.assertAlmostEqual(
            233.0, to_mm(document.pages[0]._page_box.height), delta=0.5
        )
