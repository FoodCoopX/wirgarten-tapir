from django.urls import reverse

from tapir.invoice.models import Invoice
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceDeleteViewDelete(InvoiceViewsTestBase):
    def test_delete_asAdmin_removesTheInvoice(self):
        invoice = self.build_invoice()
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 204)
        self.assertFalse(Invoice.objects.filter(id=invoice.id).exists())

    def test_delete_asMember_returns403AndKeepsTheInvoice(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member)
        self.client.force_login(member)

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)
        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())
