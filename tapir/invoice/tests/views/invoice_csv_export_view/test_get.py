from django.urls import reverse

from tapir.invoice.config import INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceCsvExportViewGet(InvoiceViewsTestBase):
    def test_get_asAdmin_containsTheInvoiceNumber(self):
        self.build_invoice()
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_export_csv"))

        self.assertStatusCode(response, 200)
        self.assertIn("RE-20260001", response.content.decode())

    def test_get_documentTypeCreditNote_exportsOnlyTheCreditNotes(self):
        # Each finance tab exports its own document type by putting it in the URL.
        self.build_invoice(number="RE-A")
        self.build_invoice(
            number="GU-A", document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_export_csv"),
            {"document_type": INVOICE_DOCUMENT_TYPE_CREDIT_NOTE},
        )

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        self.assertIn("GU-A", content)
        self.assertNotIn("RE-A", content)

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("invoice:invoice_export_csv"))

        self.assertStatusCode(response, 403)
