"""The filter options of the admin invoice list ("Rechnungen" and "Gutschriften")."""

import datetime

from django.urls import reverse

from tapir.invoice.config import (
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_DRAFT,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceAdminListConfigApiViewGet(InvoiceViewsTestBase):
    def test_get_asAdmin_yearDropdown_offersOnlyTheYearsThatOccur(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.build_invoice(
            number="RE-20250003", period_start=datetime.date(year=2025, month=1, day=1)
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list_config_api"))

        self.assertStatusCode(response, 200)
        # The year dropdown is built from the data, newest first, and only offers years that occur.
        self.assertEqual(
            ["2026", "2025"],
            [option["id"] for option in response.json()["years"]],
        )

    def test_get_asAdmin_offersOnlyUsedStatuses(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list_config_api"))

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [
                {"id": INVOICE_STATUS_CREATED, "label": "Erstellt"},
                {"id": INVOICE_STATUS_SENT, "label": "Versendet"},
                {"id": INVOICE_STATUS_CANCELLED, "label": "Storniert"},
            ],
            response.json()["statuses"],
        )
        self.assertNotIn(
            INVOICE_STATUS_DRAFT,
            [option["id"] for option in response.json()["statuses"]],
        )
