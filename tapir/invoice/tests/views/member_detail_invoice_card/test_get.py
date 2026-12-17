import datetime
import re
from unittest.mock import patch

from django.urls import reverse

from tapir.invoice.config import INVOICE_STATUS_CANCELLED
from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.models import GrowingPeriod
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, MemberFactory
from tapir.wirgarten.tests.test_utils import mock_timezone


class TestMemberDetailInvoiceCard(InvoiceViewsTestBase):
    """The invoice card and the payments card are mutually exclusive."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )

    def setUp(self):
        super().setUp()
        mock_timezone(self, now=datetime.datetime(year=2026, month=1, day=15, hour=12))
        self.member = MemberFactory.create()
        self.client.force_login(MemberFactory.create(is_superuser=True))
        self.build_invoice(member=self.member, status=INVOICE_STATUS_CANCELLED)

    def get_member_detail(self):
        return self.client.get(
            reverse("wirgarten:member_detail", args=[self.member.id])
        )

    @patch.object(MemberInvoiceOverviewService, "get_estimated_payments", autospec=True)
    def test_get_invoiceEnabled_showsTheInvoiceCardInsteadOfThePaymentsCard(
        self, mock_get_estimated_payments
    ):
        mock_get_estimated_payments.return_value = []

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        self.assertTrue(response.context["show_invoice_card"])
        self.assertFalse(response.context["show_payments_card"])
        self.assertContains(response, 'id="member-invoices"')
        self.assertNotContains(response, 'id="future_payments_card"')
        self.assertContains(response, "Storniert")

    def test_get_invoiceDisabled_showsThePaymentsCardInsteadOfTheInvoiceCard(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        self.assertFalse(response.context["show_invoice_card"])
        self.assertTrue(response.context["show_payments_card"])
        self.assertContains(response, 'id="future_payments_card"')
        self.assertNotContains(response, 'id="member-invoices"')

    def test_get_periodDropdown_ordersCurrentNextThenPastNewestFirst(self):
        past_older = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2024, month=1, day=1),
            end_date=datetime.date(year=2024, month=12, day=31),
        )
        past_newer = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2025, month=1, day=1),
            end_date=datetime.date(year=2025, month=12, day=31),
        )
        next_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=1, day=1),
            end_date=datetime.date(year=2027, month=12, day=31),
        )
        current_period = GrowingPeriod.objects.get(
            start_date=datetime.date(year=2026, month=1, day=1)
        )

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        self.assertContains(response, 'id="invoice_period_select"')
        self.assertEqual(
            [current_period.id, next_period.id, past_newer.id, past_older.id],
            [option["id"] for option in response.context["invoice_period_options"]],
        )
        # Without the parameter the card shows the current period.
        self.assertEqual(
            current_period.id, response.context["selected_invoice_period_id"]
        )

    def test_get_periodDropdown_optionsShowOnlyTheDateRange(self):
        # The dropdown is labeled "Vertragsperiode"; the option text is only the date range, so
        # the options stay short enough to fit the card on narrow screens.
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.get_member_detail()

        self.assertStatusCode(response, 200)
        self.assertTrue(response.context["invoice_period_options"])
        for option in response.context["invoice_period_options"]:
            self.assertNotIn("Vertragsperiode", option["title"])
            self.assertIn(" – ", option["title"])

    def test_get_periodParam_selectsThatPeriodAndMarksTheOption(self):
        past_newer = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2025, month=1, day=1),
            end_date=datetime.date(year=2025, month=12, day=31),
        )
        current_period = GrowingPeriod.objects.get(
            start_date=datetime.date(year=2026, month=1, day=1)
        )

        response = self.client.get(
            reverse("wirgarten:member_detail", args=[self.member.id]),
            {"invoice_period": past_newer.id},
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            past_newer.id, response.context["selected_invoice_period_id"]
        )
        content = response.content.decode()
        selected = re.findall(
            rf'<option value="{re.escape(str(past_newer.id))}"[^>]*selected[^>]*>',
            content,
        )
        self.assertEqual(1, len(selected))
        current_selected = re.findall(
            rf'<option value="{re.escape(str(current_period.id))}"[^>]*selected[^>]*>',
            content,
        )
        self.assertEqual(0, len(current_selected))
