"""The PDF template prints no VAT column and no net/VAT breakdown for an all-O document.

O carries no rate (EN 16931 BR-O-05) and the net and gross totals are the same amount, so a
"nicht steuerbar" column, a net row and a 0,00 € tax row would suggest a tax statement that does
not exist. Every other category keeps them: S and Z print their rate, E prints its reason.
"""

import datetime
from decimal import Decimal

from django.template.loader import render_to_string

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_pdf_renderer import (
    INVOICE_PDF_TEMPLATE_NAME,
    InvoicePdfRenderer,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoicePdfTemplate(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_render_allPositionsOutOfScope_showsOnlyTheTotalAmount(self):
        invoice = self._build_invoice(
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
            tax_category="O",
            tax_rate=Decimal("0.00"),
            tax_exemption_reason="Nicht steuerbar (ideeller Bereich)",
        )

        html = self._render_html(invoice)

        self.assertNotIn("MwSt.", html)
        self.assertNotIn('class="tax-rate', html)
        self.assertNotIn("nicht steuerbar", html)
        self.assertNotIn("Nicht steuerbar (ideeller Bereich)", html)
        # Only the total amount is left: no VAT column, no net row, no VAT row.
        self.assertNotIn("Gesamtkosten Netto", html)
        self.assertIn('<tr class="grand">', html)

    def test_render_standardTaxedDocument_showsTheNetRowAndTheVatRow(self):
        invoice = self._build_invoice(tax_category="S", tax_rate=Decimal("7.00"))

        html = self._render_html(invoice)

        self.assertIn("MwSt.", html)
        self.assertIn("zzgl. 7,00 % MwSt", html)
        self.assertIn("Gesamtkosten Netto", html)

    def test_render_exemptDocument_showsTheNetRowAndTheVatRow(self):
        invoice = self._build_invoice(
            tax_category="E",
            tax_rate=Decimal("0.00"),
            tax_exemption_reason="Steuerfrei nach § 4 UStG",
        )

        html = self._render_html(invoice)

        self.assertIn("MwSt.", html)
        self.assertIn("steuerfrei", html)
        self.assertIn("Gesamtkosten Netto", html)

    def test_render_allPositionsOutOfScopeCreditNote_showsOnlyTheCreditNoteAmount(
        self,
    ):
        invoice = self._build_invoice(
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            tax_category="O",
            tax_rate=Decimal("0.00"),
            tax_exemption_reason="Nicht steuerbar (ideeller Bereich)",
        )

        html = self._render_html(invoice)

        self.assertNotIn("MwSt.", html)
        self.assertNotIn('class="tax-rate', html)
        self.assertNotIn("nicht steuerbar", html)
        self.assertNotIn("Nettobetrag", html)
        self.assertIn('<tr class="grand">', html)

    def test_render_outOfScopePreview_showsOnlyTheTotalAmount(self):
        invoice = self._build_invoice(
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
            tax_category="O",
            tax_rate=Decimal("0.00"),
        )

        context = InvoicePdfRenderer.build_context(
            invoice=invoice,
            cache={},
            items=list(invoice.items.all()),
            is_preview=True,
        )

        html = render_to_string(INVOICE_PDF_TEMPLATE_NAME, context)

        self.assertNotIn("MwSt.", html)
        self.assertNotIn('class="tax-rate', html)
        self.assertNotIn("Gesamtkosten Netto", html)
        self.assertIn('<tr class="grand">', html)

    @staticmethod
    def _render_html(invoice: Invoice) -> str:
        context = InvoicePdfRenderer.build_context(invoice=invoice, cache={})
        return render_to_string(INVOICE_PDF_TEMPLATE_NAME, context)

    @staticmethod
    def _build_invoice(
        purpose: str = INVOICE_PURPOSE_PRODUCT_CONTRACTS,
        document_type: str = INVOICE_DOCUMENT_TYPE_INVOICE,
        tax_category: str = "S",
        tax_rate: Decimal = Decimal("7.00"),
        tax_exemption_reason: str = "",
    ) -> Invoice:
        sign = -1 if document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE else 1
        invoice = Invoice.objects.create(
            member=MemberFactory.create(
                first_name="Willie", last_name="Test", member_no=12345
            ),
            purpose=purpose,
            document_type=document_type,
            period_start=datetime.date(year=2026, month=1, day=1),
            period_end=datetime.date(year=2026, month=1, day=31),
            invoice_date=datetime.date(year=2026, month=1, day=1),
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name="Ernteanteile",
            period_text="01.01.2026 – 31.01.2026",
            quantity=Decimal("1.00"),
            unit_price_net=sign * Decimal("100.00"),
            tax_rate=tax_rate,
            tax_category=tax_category,
            tax_exemption_reason=tax_exemption_reason,
            amount_net=sign * Decimal("100.00"),
            amount_gross=sign * (Decimal("100.00") * (1 + tax_rate / 100)),
        )
        return invoice
