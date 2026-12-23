"""The admin invoice pages are shells: the React island renders the list from the API."""

from django.urls import reverse

from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceAdminListViewGet(InvoiceViewsTestBase):
    def test_get_asAdmin_rendersTheReactIslandForTheInvoicesTab(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        self.assertIn("Rechnungen", content)
        self.assertIn(">Finanzen<", content)
        self.assertIn('id="invoice_admin_list"', content)
        self.assertIn('data-preset="invoices"', content)
        # The filters, the table and the actions live in React, not in the server rendered page.
        self.assertNotIn("filter-form", content)

    def test_get_asAdmin_rendersTheReactIslandForTheCreditNotesTab(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_credit_note_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        self.assertIn("Gutschriften", content)
        self.assertIn('id="invoice_admin_list"', content)
        self.assertIn('data-preset="credit_notes"', content)

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 403)
