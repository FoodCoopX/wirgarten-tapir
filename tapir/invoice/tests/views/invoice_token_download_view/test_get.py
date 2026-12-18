from unittest.mock import patch

from django.urls import reverse

from tapir.invoice.services import invoice_download_token_service as token_service
from tapir.invoice.services.invoice_download_token_service import build_download_token
from tapir.invoice.tests.views.base import PDF_BYTES, InvoiceViewsTestBase


class TestInvoiceTokenDownloadViewGet(InvoiceViewsTestBase):
    def test_get_validToken_returnsPdfWithoutLogin(self):
        invoice = self.build_invoice()

        response = self.client.get(
            reverse(
                "invoice:invoice_token_download", args=[build_download_token(invoice)]
            )
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(PDF_BYTES, b"".join(response.streaming_content))

    @patch.object(token_service, "TOKEN_MAX_AGE_SECONDS", -1)
    def test_get_expiredToken_returnsHintInsteadOfPdf(self):
        invoice = self.build_invoice()
        token = build_download_token(invoice)

        response = self.client.get(
            reverse("invoice:invoice_token_download", args=[token])
        )

        self.assertStatusCode(response, 404)
        self.assertContains(response, "nicht mehr gültig", status_code=404)

    def test_get_manipulatedToken_returns404(self):
        invoice = self.build_invoice()

        response = self.client.get(
            reverse(
                "invoice:invoice_token_download",
                args=[build_download_token(invoice) + "x"],
            )
        )

        self.assertStatusCode(response, 404)

    def test_get_validToken_keepsTheInvoiceFileName(self):
        invoice = self.build_invoice(number="RE-20260042")

        response = self.client.get(
            reverse(
                "invoice:invoice_token_download", args=[build_download_token(invoice)]
            )
        )

        self.assertStatusCode(response, 200)
        self.assertIn("RE-20260042", response["Content-Disposition"])
