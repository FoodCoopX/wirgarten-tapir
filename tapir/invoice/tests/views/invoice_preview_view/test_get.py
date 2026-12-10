from django.urls import reverse

from tapir.invoice.tests.views.base import PDF_BYTES, InvoiceViewsTestBase
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoicePreviewViewGet(InvoiceViewsTestBase):
    """The inline preview of an existing invoice: a click opens the PDF instead of downloading it."""

    def test_get_ownInvoiceAsMember_isInline(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_preview", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)
        self.assertEqual("application/pdf", response["Content-Type"])
        self.assertIn("inline", response["Content-Disposition"])
        self.assertEqual(PDF_BYTES, b"".join(response.streaming_content))

    def test_get_ownInvoice_membersMayNotSeePayments_returns403(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member)
        self._set_parameter(ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, False)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_preview", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)

    def test_get_foreignInvoiceAsMember_returns403(self):
        invoice = self.build_invoice(MemberFactory.create())
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(
            reverse("invoice:invoice_preview", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)

    def test_get_foreignInvoiceAsAdmin_isInline(self):
        invoice = self.build_invoice(MemberFactory.create())
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_preview", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)
