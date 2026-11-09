import datetime
from decimal import Decimal

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_DRAFT,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.wirgarten.models import ExportedFile
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

PDF_BYTES = b"%PDF-1.4 an invoice"


class InvoiceViewsTestBase(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)

    def build_invoice(
        self,
        member=None,
        number="RE-20260001",
        period_start=datetime.date(year=2026, month=1, day=1),
        document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
        with_pdf=True,
        status=INVOICE_STATUS_DRAFT,
        sent_at=None,
    ) -> Invoice:
        invoice = Invoice.objects.create(
            member=member or MemberFactory.create(),
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            document_type=document_type,
            period_start=period_start,
            period_end=period_start.replace(day=28),
            invoice_date=period_start,
            number=number,
            status=status,
            sent_at=sent_at,
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name="Ernteanteil",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("100.00"),
            tax_rate=Decimal("7.00"),
            amount_net=Decimal("100.00"),
            amount_gross=Decimal("107.00"),
        )
        if with_pdf:
            invoice.pdf_file = ExportedFile.objects.create(
                name=f"{number}.pdf", type=ExportedFile.FileType.PDF, file=PDF_BYTES
            )
            invoice.save(update_fields=["pdf_file"])
        return invoice
