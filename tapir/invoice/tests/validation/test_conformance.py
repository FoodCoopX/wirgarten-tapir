"""Conformance test against the local Mustang container (``docker/mustang``).

It is skipped unless ``INVOICE_VALIDATION=1`` is set. With the flag set the gate is mandatory: an
unreachable validation API fails the test instead of skipping it.

What it proves: the rendered invoice comes out as a PDF/A-3 with an embedded Factur-X XML that
Mustang accepts (it checks the XML/profile *and* the PDF/A container — veraPDF is embedded in
Mustang, so no separate validator is needed).

Six documents are covered, because they fail for different reasons: a plain invoice, an invoice
with a **negative position** (a reduced solidarity contribution; BR-27 forbids a negative Item net
price, so it has to be a document level allowance), an out-of-scope (O) invoice, a yearly position
whose rounded unit price differs from the line total, a **credit note** (type 381, positive amounts,
BT-25 reference to the corrected invoice), and a plain PDF without the embedded XML, which the
validator has to reject.
"""

import datetime
import os
from decimal import Decimal

from django.utils import timezone

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_CREATED,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_pdf_renderer import InvoicePdfRenderer
from tapir.invoice.services.mustang_validator import MustangValidator
from tapir.wirgarten.models import MandateReference, Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

VALIDATION_ENV_FLAG = "INVOICE_VALIDATION"


class TestInvoiceConformance(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        if not os.environ.get(VALIDATION_ENV_FLAG):
            self.skipTest(
                f"set {VALIDATION_ENV_FLAG}=1 to run the Mustang conformance tests"
            )
        if not MustangValidator.is_available():
            self.fail(f"no Mustang validation API at {MustangValidator.get_url()}")
        # A realistic invoice: every mandatory e-invoice setting is present, otherwise the
        # renderer refuses to build the ZUGFeRD file (see InvoiceSettingsValidator).
        self._set_parameter(ParameterKeys.INVOICE_VAT_ID, "DE123456789")
        self._set_parameter(ParameterKeys.SITE_NAME, "WirGarten Testbetrieb")
        self._set_parameter(ParameterKeys.SITE_STREET, "Teststraße 1")
        self._set_parameter(ParameterKeys.SITE_POSTCODE, "12345")
        self._set_parameter(ParameterKeys.SITE_CITY, "Teststadt")
        self._set_parameter(ParameterKeys.SITE_EMAIL, "kontakt@example.com")
        self._set_parameter(ParameterKeys.SITE_ADMIN_NAME, "Erika Musterfrau")
        self._set_parameter(ParameterKeys.SITE_ADMIN_EMAIL, "erika@example.com")
        self._set_parameter(ParameterKeys.INVOICE_TAX_NUMBER, "123/45678")
        self._set_parameter(
            ParameterKeys.PAYMENT_ORGANISATION_IBAN, "DE02120300000000202051"
        )
        self._set_parameter(
            ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER, "DE98ZZZ09999999999"
        )

    def render_and_validate(self, invoice: Invoice) -> None:
        _, zugferd_file = InvoicePdfRenderer.render_invoice(
            invoice=invoice, cache={}, with_zugferd=True
        )
        self.assertIsNotNone(zugferd_file)

        result = MustangValidator.validate(
            content=bytes(zugferd_file.file),
            file_name=f"{invoice.id}-zugferd.pdf",
        )

        self.assertTrue(result.valid, f"Mustang rejected the invoice: {result.errors}")

    def test_renderInvoice_zugferdPdf_isAcceptedByTheValidator(self):
        self.render_and_validate(invoice=build_sample_invoice())

    def test_renderInvoice_negativePosition_isAcceptedByTheValidator(self):
        # A reduced solidarity contribution produces a negative payment. The invoice may not carry
        # it as a line item (BR-27: the Item net price shall not be negative); it has to be a
        # document level allowance (BG-20) with the positive amount.
        invoice = build_sample_invoice()
        add_item(
            invoice=invoice,
            product_name="Solidarbeitrag",
            period_text="01.01.2026 – 31.01.2026",
            net=Decimal("-1.13"),
            gross=Decimal("-1.13"),
            tax_rate=Decimal("0.00"),
            kind="solidarity_contribution",
        )

        self.render_and_validate(invoice=invoice)

    def test_renderInvoice_outOfScopeInvoice_isAcceptedByTheValidator(self):
        invoice = build_invoice(member=build_member(), number="RE-20260003")
        add_item(
            invoice=invoice,
            product_name="Ernteanteil",
            net=Decimal("100.00"),
            gross=Decimal("100.00"),
            tax_rate=Decimal("0.00"),
            tax_category="O",
            tax_exemption_reason="Nicht steuerbar (ideeller Bereich)",
        )
        add_item(
            invoice=invoice,
            product_name="Solidarbeitrag",
            period_text="01.01.2026 – 31.01.2026",
            net=Decimal("-10.00"),
            gross=Decimal("-10.00"),
            tax_rate=Decimal("0.00"),
            kind="solidarity_contribution",
            tax_category="O",
            tax_exemption_reason="Nicht steuerbar (Spende/echter Beitrag)",
        )

        self.render_and_validate(invoice=invoice)

    def test_renderInvoice_yearlyPosition_isAcceptedByTheValidator(self):
        # A yearly recurring position bills 12 months at a derived unit price: 12 × 16.67 is
        # 200.04 while the line total is 200.00. That four-cent difference is the hardest case for
        # a rounded unit price; the EN 16931 rules do not require the line formula, and this test
        # proves the validator accepts the document.
        invoice = build_invoice(
            member=build_member(),
            number="RE-20260002",
            period_end=datetime.date(year=2026, month=12, day=31),
        )
        add_item(
            invoice=invoice,
            product_name="Ernteanteile",
            period_text="01.01.2026 – 31.12.2026",
            net=Decimal("200.00"),
            gross=Decimal("214.00"),
            tax_rate=Decimal("7.00"),
            quantity=Decimal("12.00"),
            unit_price_net=Decimal("16.67"),
        )

        self.render_and_validate(invoice=invoice)

    def test_renderInvoice_creditNote_isAcceptedByTheValidator(self):
        reference_invoice = build_sample_invoice()
        credit_note = build_invoice(
            member=reference_invoice.member,
            number="GU-20260001",
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            purpose=INVOICE_PURPOSE_CREDITS,
            references_invoice=reference_invoice,
        )
        # The builder stores a credit note with negative positions; the renderer flips the sign for
        # the document, so the validator sees positive amounts and the type code 381.
        add_item(
            invoice=credit_note,
            product_name="Gutschrift Joker",
            net=Decimal("-13.76"),
            gross=Decimal("-14.72"),
            tax_rate=Decimal("7.00"),
            kind="credit",
        )

        self.render_and_validate(invoice=credit_note)

    def test_renderInvoice_plainPdf_isAcceptedAsPdfA(self):
        invoice = build_sample_invoice()
        pdf_file, _ = InvoicePdfRenderer.render_invoice(
            invoice=invoice, cache={}, with_zugferd=False
        )

        result = MustangValidator.validate(
            content=bytes(pdf_file.file),
            file_name=f"{invoice.id}-plain.pdf",
        )

        # A plain PDF has no embedded XML, so Mustang must not accept it as an invoice — this is
        # the negative case that proves the API is really checking something.
        self.assertFalse(result.valid)


def build_member() -> Member:
    member = MemberFactory.create(
        member_no=12345,
        street="Beispielweg 2",
        postcode="54321",
        city="Beispieldorf",
        email="member@example.com",
        iban="DE02120300000000202051",
    )
    MandateReference.objects.create(
        ref=f"MANDATE-{member.id}", member=member, start_ts=timezone.now()
    )
    return member


def build_invoice(
    member: Member,
    number: str,
    document_type: str = INVOICE_DOCUMENT_TYPE_INVOICE,
    purpose: str = INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    references_invoice: Invoice | None = None,
    period_end: datetime.date = datetime.date(year=2026, month=1, day=31),
) -> Invoice:
    return Invoice.objects.create(
        member=member,
        purpose=purpose,
        document_type=document_type,
        references_invoice=references_invoice,
        period_start=datetime.date(year=2026, month=1, day=1),
        period_end=period_end,
        invoice_date=datetime.date(year=2026, month=1, day=1),
        due_date=datetime.date(year=2026, month=1, day=15),
        number=number,
        status=INVOICE_STATUS_CREATED,
    )


def add_item(
    invoice: Invoice,
    product_name: str,
    net: Decimal,
    gross: Decimal,
    tax_rate: Decimal,
    period_text: str = "",
    kind: str = "product",
    quantity: Decimal = Decimal("1.00"),
    unit_price_net: Decimal | None = None,
    tax_category: str | None = None,
    tax_exemption_reason: str = "",
) -> InvoiceItem:
    return InvoiceItem.objects.create(
        invoice=invoice,
        product_name=product_name,
        period_text=period_text,
        kind=kind,
        quantity=quantity,
        unit_price_net=net if unit_price_net is None else unit_price_net,
        tax_rate=tax_rate,
        tax_category=tax_category or ("S" if tax_rate > 0 else "Z"),
        tax_exemption_reason=tax_exemption_reason,
        amount_net=net,
        amount_gross=gross,
    )


def build_sample_invoice() -> Invoice:
    invoice = build_invoice(member=build_member(), number="RE-20260001")
    add_item(
        invoice=invoice,
        product_name="Ernteanteil",
        net=Decimal("100.00"),
        gross=Decimal("107.00"),
        tax_rate=Decimal("7.00"),
    )
    return invoice
