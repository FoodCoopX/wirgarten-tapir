import datetime

from django.urls import reverse

from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceMonthZipViewGet(InvoiceViewsTestBase):
    def test_get_asAdmin_containsTheInvoicePdf(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_month_zip"),
            {"month_filter": "1", "year_filter": "2026"},
        )

        # Not assertStatusCode: the ZIP body is binary and that helper decodes it as UTF-8.
        self.assertEqual(200, response.status_code)
        self.assertEqual("application/zip", response["Content-Type"])
        self.assertIn(b"PK", b"".join(response.streaming_content))

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("invoice:invoice_month_zip"))

        self.assertStatusCode(response, 403)
