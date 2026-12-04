from unittest.mock import patch

from django.urls import reverse

from tapir.invoice.services.invoice_pdf_renderer import InvoicePdfRenderer
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceRecreateViewPost(InvoiceViewsTestBase):
    @patch.object(InvoicePdfRenderer, "render_invoice", autospec=True)
    def test_recreate_asAdmin_keepsTheNumberAndRendersAgain(self, mock_render_invoice):
        invoice = self.build_invoice()
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_recreate", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)
        mock_render_invoice.assert_called_once()
        invoice.refresh_from_db()
        self.assertEqual("RE-20260001", invoice.number)

    def test_recreate_asMember_returns403(self):
        invoice = self.build_invoice()
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.post(
            reverse("invoice:invoice_recreate", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)
