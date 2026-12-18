"""Guards the contract between the renderer, the ZUGFeRD builder and the PDF template.

The builder and the template read a fixed set of context keys
(``context["member"]["mandate_reference"]`` and friends). A missing key used to surface as a
``KeyError`` only inside the conformance test, which skips itself without the Mustang container — so
the keys are asserted here, always. The behaviour of the values the template prints as text (the
split of the frozen item description, the gross unit price, the payment sentence, the salutation)
and the options of the two PDF kinds are asserted here as well.
"""

import datetime
from decimal import Decimal

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_ITEM_KIND_DELIVERY_CHARGE,
    INVOICE_ITEM_KIND_PRODUCT,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_pdf_renderer import InvoicePdfRenderer
from tapir.invoice.services.zugferd_metadata_builder import ZugferdMetadataBuilder
from tapir.payments.models import MemberPaymentRhythm
from tapir.wirgarten.parameter_definitions.parameter_definitions_invoice import (
    INVOICE_PDF_KIND_MINIMAL,
    INVOICE_PDF_KIND_ZUGFERD,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

CONTEXT_KEYS = [
    "invoice",
    "items",
    "tax_groups",
    "totals",
    "company",
    "member",
    "title",
    "is_credit_note",
    "show_vat",
    "reference_invoice",
    "pdf_title",
    "producer",
    "intro_text",
    "footer_text",
    "legal_footer_text",
    "payment_terms",
    "buyer_reference",
]
COMPANY_KEYS = [
    "name",
    "street",
    "postcode",
    "city",
    "email",
    "phone",
    "website",
    "contact_name",
    "contact_phone",
    "contact_email",
    "vat_id",
    "tax_number",
    "iban",
    "bic",
    "bank_name",
    "creditor_identifier",
    "show_vat_id",
]
MEMBER_KEYS = [
    "name",
    "first_name",
    "street",
    "street_2",
    "postcode",
    "city",
    "member_number",
    "email",
    "iban",
    "mandate_reference",
]
ITEM_KEYS = [
    "description",
    "product_name",
    "period_text",
    "kind",
    "quantity",
    "unit_price_net",
    "unit_price_gross",
    "tax_category",
    "tax_rate",
    "tax_rate_label",
    "tax_exemption_reason",
    "tax_exemption_reason_code",
    "amount_net",
    "amount_gross",
]
TOTAL_KEYS = ["net", "tax", "gross"]


class TestInvoicePdfRendererContext(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_buildContext_containsEveryKeyTheBuilderAndTheTemplateRead(self):
        context = InvoicePdfRenderer.build_context(
            invoice=self._build_invoice(), cache={}
        )

        for key in CONTEXT_KEYS:
            self.assertIn(key, context)
        for key in COMPANY_KEYS:
            self.assertIn(key, context["company"])
        for key in MEMBER_KEYS:
            self.assertIn(key, context["member"])
        for key in ITEM_KEYS:
            self.assertIn(key, context["items"][0])
        for key in TOTAL_KEYS:
            self.assertIn(key, context["totals"])

    def test_buildContext_withoutItems_hasZeroTotals(self):
        invoice = Invoice.objects.create(
            member=MemberFactory.create(member_no=12345),
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=datetime.date(year=2026, month=1, day=1),
            period_end=datetime.date(year=2026, month=1, day=31),
            invoice_date=datetime.date(year=2026, month=1, day=1),
            number="RE-20269999",
        )

        context = InvoicePdfRenderer.build_context(invoice=invoice, cache={})

        self.assertEqual(Decimal("0.00"), context["totals"]["net"])
        self.assertEqual(Decimal("0.00"), context["totals"]["tax"])
        self.assertEqual(Decimal("0.00"), context["totals"]["gross"])

    def test_buildContext_buyerReference_isEmptyWhenItsParameterIsOff(self):
        context = InvoicePdfRenderer.build_context(
            invoice=self._build_invoice(), cache={}
        )

        self.assertEqual("", context["buyer_reference"])

    def test_buildContext_pdfTitle_isTitlePlusInvoiceNumber(self):
        context = InvoicePdfRenderer.build_context(
            invoice=self._build_invoice(), cache={}
        )

        self.assertEqual("Rechnung RE-20260001", context["pdf_title"])

    def test_buildContext_productNameAndPeriod_areSeparate(self):
        context = InvoicePdfRenderer.build_context(
            invoice=self._build_invoice(
                product_name="Ernteanteile, klein",
                period_text="01.01.2026 – 31.01.2026",
            ),
            cache={},
        )

        self.assertEqual("Ernteanteile, klein", context["items"][0]["product_name"])
        self.assertEqual("01.01.2026 – 31.01.2026", context["items"][0]["period_text"])

    def test_buildContext_itemWithoutPeriod_hasAnEmptyPeriod(self):
        context = InvoicePdfRenderer.build_context(
            invoice=self._build_invoice(
                product_name="Gutschrift Joker", period_text=""
            ),
            cache={},
        )

        self.assertEqual("Gutschrift Joker", context["items"][0]["product_name"])
        self.assertEqual("", context["items"][0]["period_text"])

    def test_buildContext_unitPriceGross_includesTheTaxRate(self):
        context = InvoicePdfRenderer.build_context(
            invoice=self._build_invoice(), cache={}
        )

        self.assertEqual(Decimal("107.00"), context["items"][0]["unit_price_gross"])

    def test_buildContext_introText_replacesTheFirstNameToken(self):
        self._set_parameter(
            ParameterKeys.INVOICE_PDF_INTRO_TEXT,
            "Moin {vorname},\nanbei erhältst du die Rechnung.",
        )

        context = InvoicePdfRenderer.build_context(
            invoice=self._build_invoice(), cache={}
        )

        self.assertEqual(
            "Moin Willie,\nanbei erhältst du die Rechnung.", context["intro_text"]
        )

    def test_buildContext_paymentTerms_pointAtThePaymentTermsWithoutRepeatingTheDate(
        self,
    ):
        self._set_parameter(ParameterKeys.PAYMENT_DUE_DAY, 15)
        invoice = self._build_invoice()

        context = InvoicePdfRenderer.build_context(invoice=invoice, cache={})

        self.assertEqual(
            "Der Betrag wird zum vereinbarten Zahlungsziel per SEPA-Lastschriftmandat von uns "
            "eingezogen.",
            context["payment_terms"],
        )
        self.assertNotIn("15", context["payment_terms"])

    def test_buildContext_creditNote_isTitledGutschriftAndShowsPositiveAmounts(self):
        reference = self._build_invoice()
        credit_note = Invoice.objects.create(
            member=reference.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=reference,
            period_start=datetime.date(year=2026, month=2, day=1),
            period_end=datetime.date(year=2026, month=2, day=28),
            invoice_date=datetime.date(year=2026, month=2, day=1),
            number="GU-20260001",
        )
        InvoiceItem.objects.create(
            invoice=credit_note,
            product_name="Gutschrift Joker",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("-10.00"),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal("-10.00"),
            amount_gross=Decimal("-10.00"),
        )

        context = InvoicePdfRenderer.build_context(invoice=credit_note, cache={})

        self.assertTrue(context["is_credit_note"])
        self.assertEqual("Gutschrift", context["title"])
        self.assertEqual(reference, context["reference_invoice"])
        self.assertEqual(Decimal("10.00"), context["totals"]["gross"])
        self.assertEqual(Decimal("10.00"), context["items"][0]["amount_gross"])
        self.assertEqual("Gutschrift GU-20260001", context["pdf_title"])

    def test_buildFacturXXml_invoice_hasTheInvoiceTypeAndNamespaces(self):
        invoice = self._build_invoice()
        context = InvoicePdfRenderer.build_context(invoice=invoice, cache={})

        xml = ZugferdMetadataBuilder.build_factur_x_xml(
            invoice=invoice, context=context
        ).decode()

        self.assertIn("CrossIndustryInvoice", xml)
        self.assertIn(">380<", xml)
        self.assertIn("ReusableAggregateBusinessInformationEntity", xml)

    def test_buildFacturXXml_creditNote_isType381WithReferenceAndAllowance(self):
        reference = self._build_invoice()
        credit_note = Invoice.objects.create(
            member=reference.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=reference,
            period_start=datetime.date(year=2026, month=2, day=1),
            period_end=datetime.date(year=2026, month=2, day=28),
            invoice_date=datetime.date(year=2026, month=2, day=1),
            number="GU-20260001",
        )
        InvoiceItem.objects.create(
            invoice=credit_note,
            product_name="Gutschrift Joker",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("-10.00"),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal("-10.00"),
            amount_gross=Decimal("-10.00"),
        )
        context = InvoicePdfRenderer.build_context(invoice=credit_note, cache={})

        xml = ZugferdMetadataBuilder.build_factur_x_xml(
            invoice=credit_note, context=context
        ).decode()

        self.assertIn(">381<", xml)
        self.assertIn("InvoiceReferencedDocument", xml)
        self.assertIn(reference.number, xml)
        self.assertIn(">10.00<", xml)

    def test_buildFacturXXml_negativePosition_isADocumentLevelAllowance(self):
        invoice = self._build_invoice()
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name="Solidaritätsbeitrag",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("-10.00"),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal("-10.00"),
            amount_gross=Decimal("-10.00"),
        )
        context = InvoicePdfRenderer.build_context(invoice=invoice, cache={})

        xml = ZugferdMetadataBuilder.build_factur_x_xml(
            invoice=invoice, context=context
        ).decode()

        self.assertIn(">380<", xml)
        self.assertIn("SpecifiedTradeAllowanceCharge", xml)

    def test_buildFacturXXml_monthBasedPosition_writesTheMonthUnitCode(self):
        invoice = self._build_invoice()
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name="Ernteanteile",
            period_text="01.01.2026 – 30.06.2026",
            kind=INVOICE_ITEM_KIND_PRODUCT,
            quantity=Decimal("6.00"),
            unit_price_net=Decimal("33.33"),
            tax_rate=Decimal("7.00"),
            amount_net=Decimal("200.00"),
            amount_gross=Decimal("214.00"),
        )
        context = InvoicePdfRenderer.build_context(invoice=invoice, cache={})

        xml = ZugferdMetadataBuilder.build_factur_x_xml(
            invoice=invoice, context=context
        ).decode()

        self.assertIn('unitCode="MON"', xml)
        self.assertIn(">6.00<", xml)
        self.assertIn(">33.33<", xml)
        self.assertIn(">200.00<", xml)

    def test_buildFacturXXml_oneOffPosition_keepsThePieceUnitCode(self):
        invoice = self._build_invoice()
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name="Lieferzuschlag",
            kind=INVOICE_ITEM_KIND_DELIVERY_CHARGE,
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("5.00"),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal("5.00"),
            amount_gross=Decimal("5.00"),
        )
        context = InvoicePdfRenderer.build_context(invoice=invoice, cache={})

        xml = ZugferdMetadataBuilder.build_factur_x_xml(
            invoice=invoice, context=context
        ).decode()

        self.assertNotIn('unitCode="MON"', xml)

    def test_buildRdfMetadata_hasNoXmlDeclaration(self):
        invoice = self._build_invoice()
        context = InvoicePdfRenderer.build_context(invoice=invoice, cache={})

        rdf = ZugferdMetadataBuilder.build_rdf_metadata(context=context).decode()

        self.assertNotIn("<?xml", rdf)
        self.assertIn("fx:ConformanceLevel", rdf)

    def test_renderInvoice_storesThePdf(self):
        invoice = self._build_invoice()

        pdf_file, _ = InvoicePdfRenderer.render_invoice(invoice=invoice, cache={})

        self.assertIsNotNone(pdf_file)
        invoice.refresh_from_db()
        self.assertEqual(pdf_file, invoice.pdf_file)

    def test_buildPdfOptions_minimalKind_optimisesTheImages(self):
        self._set_parameter(ParameterKeys.INVOICE_PDF_KIND, INVOICE_PDF_KIND_MINIMAL)

        self.assertEqual(
            {"optimize_images": True, "jpeg_quality": 60},
            InvoicePdfRenderer._build_pdf_options(cache={}),
        )

    def test_buildPdfOptions_zugferdKind_keepsTheWeasyPrintDefaults(self):
        self._set_parameter(ParameterKeys.INVOICE_PDF_KIND, INVOICE_PDF_KIND_ZUGFERD)

        self.assertEqual({}, InvoicePdfRenderer._build_pdf_options(cache={}))

    def test_renderInvoice_minimalKind_writesOnlyTheSmallPdf(self):
        # Validation would run for real here and needs the Mustang container; the options are the
        # subject of this test, not the validator.
        self._set_parameter(ParameterKeys.INVOICE_VALIDATE_RENDERED_PDF, False)
        self._set_parameter(ParameterKeys.INVOICE_PDF_KIND, INVOICE_PDF_KIND_MINIMAL)
        invoice = self._build_invoice()

        pdf_file, zugferd_file = InvoicePdfRenderer.render_invoice(
            invoice=invoice, cache={}
        )

        self.assertIsNotNone(pdf_file)
        self.assertIsNone(zugferd_file)
        invoice.refresh_from_db()
        self.assertIsNotNone(invoice.pdf_file)
        self.assertIsNone(invoice.zugferd_file)

    def test_buildContext_outOfScopeDocument_hidesTheVatIdAndLabelsTheItem(self):
        invoice = self._build_invoice(
            tax_rate=Decimal("0.00"),
            tax_category="O",
            tax_exemption_reason="Nicht steuerbar (ideeller Bereich)",
        )

        context = InvoicePdfRenderer.build_context(invoice=invoice, cache={})

        self.assertTrue(context["is_out_of_scope_document"])
        self.assertFalse(context["show_vat"])
        self.assertFalse(context["company"]["show_vat_id"])
        self.assertEqual("nicht steuerbar", context["items"][0]["tax_rate_label"])
        self.assertEqual(
            "Nicht steuerbar (ideeller Bereich)",
            context["tax_groups"][0]["label"],
        )

    def test_buildContext_exemptDocument_showsTheExemptionReason(self):
        invoice = self._build_invoice(
            tax_rate=Decimal("0.00"),
            tax_category="E",
            tax_exemption_reason="Steuerfrei nach § 4 UStG",
        )

        context = InvoicePdfRenderer.build_context(invoice=invoice, cache={})

        self.assertFalse(context["is_out_of_scope_document"])
        self.assertTrue(context["show_vat"])
        self.assertEqual("steuerfrei", context["items"][0]["tax_rate_label"])
        self.assertEqual("steuerfrei", context["tax_groups"][0]["label"])
        self.assertEqual("Steuerfrei nach § 4 UStG", context["tax_groups"][0]["reason"])

    def _build_invoice(
        self,
        product_name: str = "Ernteanteile",
        period_text: str = "01.01.2026 – 31.01.2026",
        tax_rate: Decimal = Decimal("7.00"),
        tax_category: str = "S",
        tax_exemption_reason: str = "",
    ) -> Invoice:
        invoice = Invoice.objects.create(
            member=MemberFactory.create(member_no=12345, first_name="Willie"),
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=datetime.date(year=2026, month=1, day=1),
            period_end=datetime.date(year=2026, month=1, day=31),
            invoice_date=datetime.date(year=2026, month=1, day=1),
            number="RE-20260001",
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name=product_name,
            period_text=period_text,
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("100.00"),
            tax_rate=tax_rate,
            tax_category=tax_category,
            tax_exemption_reason=tax_exemption_reason,
            amount_net=Decimal("100.00"),
            amount_gross=Decimal("107.00"),
        )
        return invoice
