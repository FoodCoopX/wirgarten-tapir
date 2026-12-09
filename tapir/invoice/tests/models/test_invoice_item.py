from tapir.invoice.models import InvoiceItem
from tapir.invoice.tests.models.helpers import build_invoice
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoiceItem(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_create_storesSnapshotOfTheAmounts(self):
        invoice = build_invoice(MemberFactory.create())
        item = InvoiceItem.objects.create(
            invoice=invoice,
            product_name="Ernteanteil 1",
            kind="product",
            quantity=1,
            unit_price_net=100,
            tax_rate=7,
            amount_net=100,
            amount_gross=107,
        )

        item.refresh_from_db()
        self.assertEqual("Ernteanteil 1", item.product_name)
        self.assertEqual("product", item.kind)
        self.assertEqual(1, item.quantity)
        self.assertEqual(100, item.unit_price_net)
        self.assertEqual(7, item.tax_rate)
        self.assertEqual(100, item.amount_net)
        self.assertEqual(107, item.amount_gross)
        self.assertEqual(1, invoice.items.count())

    def test_deletingThePayment_keepsTheItemAndNullsTheLink(self):
        payment = PaymentFactory.create()
        invoice = build_invoice(MemberFactory.create())
        item = InvoiceItem.objects.create(
            invoice=invoice,
            payment=payment,
            product_name="Ernteanteil 1",
            quantity=1,
            unit_price_net=100,
            tax_rate=7,
            amount_net=100,
            amount_gross=107,
        )

        payment.delete()

        item.refresh_from_db()
        self.assertIsNone(item.payment)
        self.assertEqual(107, item.amount_gross)
