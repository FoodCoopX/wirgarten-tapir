import io

from pypdf import PdfReader

from tapir.invoice.tests.factories import create_invoice_with_item
from tapir.invoice.tests.services.pdf_layout import render_invoice_document
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoicePdfPreviewWatermark(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_renderPreview_showsTheWatermarkOnEveryPage(self):
        invoice, _ = create_invoice_with_item(item_count=30)

        document = render_invoice_document(invoice=invoice, cache={}, is_preview=True)
        reader = PdfReader(io.BytesIO(document.write_pdf()))

        self.assertGreaterEqual(len(reader.pages), 2)
        for page in reader.pages:
            self.assertIn("VORSCHAU", page.extract_text())
