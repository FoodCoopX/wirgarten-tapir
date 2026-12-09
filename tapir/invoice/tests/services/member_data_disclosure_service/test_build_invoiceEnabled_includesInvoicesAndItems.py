import datetime
from decimal import Decimal

from tapir.core.services.member_data_disclosure_service import (
    MemberDataDisclosureService,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestMemberDataDisclosureService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_build_invoiceEnabled_includesInvoicesAndItems(self):
        member = MemberFactory.create()
        invoice = Invoice.objects.create(
            member=member,
            purpose="product_contracts",
            period_start=datetime.date(2026, 1, 1),
            period_end=datetime.date(2026, 1, 31),
            invoice_date=datetime.date(2026, 1, 1),
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name="Gemüseanteil",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("10.00"),
            tax_rate=Decimal("7.00"),
            amount_net=Decimal("10.00"),
            amount_gross=Decimal("10.70"),
        )

        data = MemberDataDisclosureService.build(member=member, cache={})
        sections = {section["key"]: section for section in data["sections"]}

        self.assertEqual(1, len(sections["invoices"]["records"]))
        self.assertEqual(1, len(sections["invoice_items"]["records"]))
