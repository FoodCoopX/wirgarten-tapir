from unittest.mock import patch

from django.urls import reverse

from tapir.invoice.config import INVOICE_STATUS_CANCELLED
from tapir.invoice.services.invoice_pdf_renderer import InvoicePdfRenderer
from tapir.invoice.tests.views.base import PDF_BYTES, InvoiceViewsTestBase
from tapir.wirgarten.parameter_keys import ParameterKeys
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

    def test_get_cancelledInvoice_returnsPdf(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member, status=INVOICE_STATUS_CANCELLED)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(PDF_BYTES, b"".join(response.streaming_content))

    def test_get_ownInvoice_membersMayNotSeePayments_returns403(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member)
        self._set_parameter(ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, False)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)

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

    @patch.object(InvoicePdfRenderer, "render_invoice", autospec=True)
    def test_get_invoiceWithoutPdf_rendersItOnFirstAccess(self, mock_render_invoice):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member, with_pdf=False)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        # The renderer is mocked here, so the file is still missing and the answer stays a 404; what
        # this covers is that the download no longer gives up before rendering once.
        mock_render_invoice.assert_called_once()
        self.assertNotIn("with_zugferd", mock_render_invoice.call_args.kwargs)
        self.assertStatusCode(response, 404)
