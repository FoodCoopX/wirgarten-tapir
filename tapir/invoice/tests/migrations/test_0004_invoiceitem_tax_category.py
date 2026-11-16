import datetime
from decimal import Decimal

from django_test_migrations.contrib.unittest_case import MigratorTestCase

MIGRATION_BEFORE = ("invoice", "0003_invoice_zugferd_file")
MIGRATION_AFTER = ("invoice", "0004_invoiceitem_tax_category_and_more")


class InvoiceTaxCategoryMigratorTestCase(MigratorTestCase):
    migrate_from = MIGRATION_BEFORE
    migrate_to = MIGRATION_AFTER

    def _create_invoice(self):
        member = self.old_state.apps.get_model("wirgarten", "Member").objects.create(
            username="migration_member",
            email="migration_member@example.com",
            member_no=1,
        )
        invoice = self.old_state.apps.get_model("invoice", "Invoice").objects.create(
            member_id=member.id,
            purpose="product_contracts",
            period_start=datetime.date(year=2026, month=1, day=1),
            period_end=datetime.date(year=2026, month=1, day=31),
            invoice_date=datetime.date(year=2026, month=1, day=1),
        )
        return invoice

    def _create_item(self, invoice, description: str, tax_rate: Decimal):
        return self.old_state.apps.get_model("invoice", "InvoiceItem").objects.create(
            invoice_id=invoice.id,
            description=description,
            kind="product",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("100.00"),
            tax_rate=tax_rate,
            amount_net=Decimal("100.00"),
            amount_gross=Decimal("100.00"),
        )


class TestInvoiceTaxCategoryForward(InvoiceTaxCategoryMigratorTestCase):
    def prepare(self):
        invoice = self._create_invoice()
        self.zero_item = self._create_item(invoice, "zero", Decimal("0.00"))
        self.standard_item = self._create_item(invoice, "standard", Decimal("7.00"))

    def test_forward_mapsZeroToZAndOtherRatesToS(self):
        item_class = self.new_state.apps.get_model("invoice", "InvoiceItem")

        self.assertEqual("Z", item_class.objects.get(id=self.zero_item.id).tax_category)
        self.assertEqual(
            "S", item_class.objects.get(id=self.standard_item.id).tax_category
        )


class TestInvoiceTaxCategoryBackward(InvoiceTaxCategoryMigratorTestCase):
    migrate_from = MIGRATION_AFTER
    migrate_to = MIGRATION_BEFORE

    def prepare(self):
        invoice = self._create_invoice()
        item_class = self.old_state.apps.get_model("invoice", "InvoiceItem")
        self.item = item_class.objects.create(
            invoice_id=invoice.id,
            description="categorized",
            kind="product",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("100.00"),
            tax_rate=Decimal("7.00"),
            tax_category="S",
            tax_exemption_reason="Steuerfrei nach § 4 UStG",
            tax_exemption_reason_code="VATEX-EU-132",
            amount_net=Decimal("100.00"),
            amount_gross=Decimal("107.00"),
        )

    def test_backward_clearsTheTaxCategoryFields(self):
        item_class = self.new_state.apps.get_model("invoice", "InvoiceItem")
        item = item_class.objects.get(id=self.item.id)

        self.assertFalse(hasattr(item, "tax_category"))
        self.assertFalse(hasattr(item, "tax_exemption_reason"))
        self.assertFalse(hasattr(item, "tax_exemption_reason_code"))
