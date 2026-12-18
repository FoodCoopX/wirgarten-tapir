import datetime
from unittest.mock import patch

from django.urls import reverse

from tapir.invoice.config import INVOICE_STATUS_CANCELLED
from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, MemberFactory
from tapir.wirgarten.tests.test_utils import mock_timezone


class TestMemberDetailInvoiceCard(InvoiceViewsTestBase):
    """The invoice card shows the current invoice and the next two; the modal shows the rest."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2025, month=1, day=1),
            end_date=datetime.date(year=2025, month=12, day=31),
        )
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=1, day=1),
            end_date=datetime.date(year=2027, month=12, day=31),
        )

    def setUp(self):
        super().setUp()
        mock_timezone(self, now=datetime.datetime(year=2026, month=1, day=15, hour=12))
        self.member = MemberFactory.create()
        self.client.force_login(MemberFactory.create(is_superuser=True))

    def get_member_detail(self):
        return self.client.get(
            reverse("wirgarten:member_detail", args=[self.member.id])
        )

    def build_invoice_in_month(self, month: int, year: int = 2026):
        return self.build_invoice(
            member=self.member,
            number=f"RE-{year}{month:02d}01",
            period_start=datetime.date(year=year, month=month, day=1),
            status=INVOICE_STATUS_CANCELLED,
        )

    @patch.object(MemberInvoiceOverviewService, "get_estimated_payments", autospec=True)
    def test_get_invoiceEnabled_showsThePaymentsCardAndTheInvoiceCard(
        self, mock_get_estimated_payments
    ):
        mock_get_estimated_payments.return_value = []
        self.build_invoice_in_month(1)

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        self.assertTrue(response.context["show_invoice_card"])
        self.assertTrue(response.context["show_payments_card"])
        self.assertContains(response, 'id="member-invoices"')
        self.assertContains(response, 'id="future_payments_card"')
        self.assertContains(response, "Storniert")

    def test_get_invoiceDisabled_showsThePaymentsCardWithoutTheInvoiceCard(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        self.assertFalse(response.context["show_invoice_card"])
        self.assertTrue(response.context["show_payments_card"])
        self.assertNotContains(response, 'id="member-invoices"')
        self.assertContains(response, 'id="future_payments_card"')

    def test_get_card_showsTheCurrentInvoiceAndTheNextTwo(self):
        for month in (1, 2, 3, 4):
            self.build_invoice_in_month(month)

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        rows = response.context["member_invoice_card_rows"]
        self.assertEqual(3, len(rows))
        self.assertEqual(
            [datetime.date(year=2026, month=month, day=1) for month in (1, 2, 3)],
            [row["period_start"] for row in rows],
        )
        # The former growing period dropdown is gone: the modal shows all periods instead.
        self.assertNotContains(response, 'id="invoice_period_select"')

    def test_get_card_continuesIntoTheNextGrowingPeriod(self):
        self.build_invoice_in_month(12)
        self.build_invoice_in_month(1, year=2027)

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [
                datetime.date(year=2026, month=12, day=1),
                datetime.date(year=2027, month=1, day=1),
            ],
            [
                row["period_start"]
                for row in response.context["member_invoice_card_rows"]
            ],
        )

    def test_get_modal_listsAllUpcomingInvoicesOfBothPeriods(self):
        for month in (1, 2, 3, 4):
            self.build_invoice_in_month(month)
        self.build_invoice_in_month(1, year=2027)

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        future_blocks = response.context["member_invoice_future_blocks"]
        self.assertEqual(2, len(future_blocks))
        self.assertEqual(
            ["2026", "2027"], [block["title"][-4:] for block in future_blocks]
        )
        self.assertEqual(5, sum(len(block["rows"]) for block in future_blocks))
        self.assertContains(response, 'id="member-invoices-modal"')
        self.assertContains(response, 'id="member-invoice-past-toggle"')

    def test_get_pastInvoices_stayHiddenUntilTheToggle(self):
        self.build_invoice_in_month(1)
        self.build_invoice(
            member=self.member,
            number="RE-20251201",
            period_start=datetime.date(year=2025, month=12, day=1),
            status=INVOICE_STATUS_CANCELLED,
        )

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        self.assertEqual(1, len(response.context["member_invoice_past_blocks"]))
        self.assertContains(response, 'id="member-invoice-past-tables" class="d-none"')

    def test_get_card_carriesTheHelpTextExplainingPreviews(self):
        self.build_invoice_in_month(1)

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        self.assertIn("Vorschau", response.context["member_invoice_help"])
        self.assertContains(response, "Alle Rechnungen")
