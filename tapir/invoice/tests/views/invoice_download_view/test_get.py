from django.urls import reverse

from tapir.invoice.tests.views.base import PDF_BYTES, InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceDownloadViewGet(InvoiceViewsTestBase):
    def test_get_ownInvoice_returnsPdf(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)
        self.assertEqual("application/pdf", response["Content-Type"])
        self.assertEqual(PDF_BYTES, b"".join(response.streaming_content))

    def test_get_foreignInvoiceAsMember_returns403(self):
        invoice = self.build_invoice(MemberFactory.create())
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)

    def test_get_foreignInvoiceAsAdmin_returnsPdf(self):
        invoice = self.build_invoice(MemberFactory.create())
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)

    def test_get_invoiceWithoutPdf_returns404(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member, with_pdf=False)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 404)
