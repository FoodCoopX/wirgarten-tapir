import datetime

from django.urls import reverse

from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceAdminListViewGet(InvoiceViewsTestBase):
    def test_get_asAdmin_filtersByMonthAndYear(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.build_invoice(
            number="RE-20260002", period_start=datetime.date(year=2026, month=2, day=1)
        )
        self.build_invoice(
            number="RE-20250003", period_start=datetime.date(year=2025, month=1, day=1)
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_admin_list"),
            {"month_filter": "1", "year_filter": "2026"},
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            ["RE-20260001"],
            [invoice.number for invoice in response.context["invoices"]],
        )

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 403)
