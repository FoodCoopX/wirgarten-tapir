"""The data of the "Rechnungen" card on the member page.

The interesting part is the split between the invoices that exist and the ones that are still to
come: the latter are built from the payments ``MonthPaymentBuilder`` estimates, so the tests patch
that estimation instead of building a full subscription and payment history. The card shows the
current growing period, the next one behind a fold-out and the past ones (invoices *and* payments)
behind another.
"""

import datetime
from decimal import Decimal
from unittest.mock import patch

from django.urls import reverse

from tapir.invoice.config import (
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_DRAFT,
)
from tapir.payments.config import PAYMENT_TYPE_CREDIT_PAYOUT
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.payments.config import PAYMENT_TYPE_CREDIT_PAYOUT
from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.tests.factories import MemberCreditFactory
from tapir.wirgarten.models import TaxRate
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MandateReferenceFactory,
    MemberFactory,
    PaymentFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestMemberInvoiceOverviewService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        cls.product_type = ProductTypeFactory.create(name="Ernteanteile")
        TaxRate.objects.create(
            product_type=cls.product_type,
            tax_rate=0.07,
            valid_from=datetime.date(year=2025, month=1, day=1),
        )
        cls.previous_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2025, month=1, day=1),
            end_date=datetime.date(year=2025, month=12, day=31),
        )
        cls.current_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )
        cls.next_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=1, day=1),
            end_date=datetime.date(year=2027, month=12, day=31),
        )

    def setUp(self):
        super().setUp()
        mock_timezone(self, now=datetime.datetime(year=2026, month=1, day=15, hour=12))
        self.member = MemberFactory.create()
        MemberPaymentRhythm.objects.create(
            member=self.member,
            rhythm=MemberPaymentRhythm.Rhythm.MONTHLY,
            valid_from=datetime.date(year=2025, month=1, day=1),
        )
        self.mandate_ref = MandateReferenceFactory.create(member=self.member)

    def build_existing_invoice(
        self,
        period_start: datetime.date = datetime.date(year=2026, month=1, day=1),
        number: str = "RE-20260001",
    ) -> Invoice:
        invoice = Invoice.objects.create(
            member=self.member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=period_start,
            period_end=period_start.replace(day=28),
            invoice_date=period_start,
            number=number,
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name="Ernteanteile",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("100.00"),
            tax_rate=Decimal("7.00"),
            amount_net=Decimal("100.00"),
            amount_gross=Decimal("107.00"),
        )
        return invoice

    def build_estimated_payment(self, first_of_month: datetime.date):
        return PaymentFactory.build(
            mandate_ref=self.mandate_ref,
            type="Ernteanteile",
            amount=Decimal("107.00"),
            due_date=first_of_month,
            subscription_payment_range_start=first_of_month,
            subscription_payment_range_end=first_of_month.replace(day=28),
        )

    def test_getCurrentAndNextGrowingPeriods_returnsTheCurrentAndTheFollowing(self):
        self.assertEqual(
            [self.current_period, self.next_period],
            MemberInvoiceOverviewService.get_current_and_next_growing_periods(cache={}),
        )

    @patch.object(MemberInvoiceOverviewService, "get_estimated_payments", autospec=True)
    def test_getOverview_currentPeriodHasTheInvoicesAndThePreviews(
        self, mock_get_estimated_payments
    ):
        invoice = self.build_existing_invoice()
        mock_get_estimated_payments.return_value = [
            self.build_estimated_payment(datetime.date(year=2026, month=2, day=1)),
        ]

        overview = MemberInvoiceOverviewService.get_overview(
            member=self.member, cache={}
        )

        current_block = overview["current_period"]
        january, february = current_block["rows"]
        self.assertFalse(january["is_preview"])
        self.assertEqual("RE-20260001", january["number"])
        self.assertEqual(INVOICE_STATUS_DRAFT, january["status"])
        self.assertEqual(
            datetime.date(year=2026, month=1, day=1), january["invoice_date"]
        )
        self.assertEqual(
            reverse("invoice:invoice_preview", args=[invoice.id]), january["url"]
        )
        self.assertEqual(INVOICE_STATUS_CREATED, february["status"])

        self.assertTrue(february["is_preview"])
        self.assertIsNone(february["number"])
        self.assertEqual(
            datetime.date(year=2026, month=2, day=1), february["period_start"]
        )
        self.assertEqual(
            datetime.date(year=2026, month=2, day=28), february["period_end"]
        )
        # The date the invoice will carry when it is created: the start of its period.
        self.assertEqual(
            datetime.date(year=2026, month=2, day=1), february["invoice_date"]
        )
        self.assertEqual(Decimal("107.00"), february["total_gross"])
        self.assertEqual(
            reverse(
                "invoice:invoice_potential_preview",
                args=[
                    self.member.id,
                    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
                    "2026-02-01",
                ],
            ),
            february["url"],
        )

    @patch.object(MemberInvoiceOverviewService, "get_estimated_payments", autospec=True)
    def test_getOverview_cancelledInvoice_staysInTheRowsWithItsStatus(
        self, mock_get_estimated_payments
    ):
        invoice = self.build_existing_invoice()
        invoice.status = INVOICE_STATUS_CANCELLED
        invoice.save(update_fields=["status", "updated_at"])

        mock_get_estimated_payments.return_value = []
        overview = MemberInvoiceOverviewService.get_overview(
            member=self.member, cache={}
        )

        rows = overview["current_period"]["rows"]
        self.assertEqual([invoice.number], [row["number"] for row in rows])
        self.assertEqual(INVOICE_STATUS_CANCELLED, rows[0]["status"])

    @patch.object(MemberInvoiceOverviewService, "get_estimated_payments", autospec=True)
    def test_getOverview_nextPeriodIsAFoldOutBlockOfPreviews(
        self, mock_get_estimated_payments
    ):
        mock_get_estimated_payments.return_value = [
            self.build_estimated_payment(datetime.date(year=2027, month=1, day=1)),
        ]

        overview = MemberInvoiceOverviewService.get_overview(
            member=self.member, cache={}
        )

        next_block = overview["next_period"]
        self.assertIn("2027", next_block["title"])
        self.assertEqual(1, len(next_block["rows"]))
        self.assertTrue(next_block["rows"][0]["is_preview"])
        self.assertEqual(
            datetime.date(year=2027, month=1, day=1),
            next_block["rows"][0]["period_start"],
        )

    def test_getOverview_pastPeriodsAreBlocksWithInvoicesOnly(self):
        past_invoice = self.build_existing_invoice(
            period_start=datetime.date(year=2025, month=12, day=1),
            number="RE-20250001",
        )
        PaymentFactory.create(
            mandate_ref=self.mandate_ref,
            type="Ernteanteile",
            amount=Decimal("50.00"),
            due_date=datetime.date(year=2025, month=12, day=5),
            subscription_payment_range_start=None,
            subscription_payment_range_end=None,
        )

        overview = MemberInvoiceOverviewService.get_overview(
            member=self.member, cache={}
        )

        self.assertEqual(1, len(overview["past_periods"]))
        past_block = overview["past_periods"][0]
        self.assertIn("2025", past_block["title"])
        # A period that is over has no invoice previews: only the invoices that exist.
        self.assertEqual(
            [past_invoice.number], [row["number"] for row in past_block["rows"]]
        )
        # The card lists invoices only: the past block has no payments entry.

    @patch.object(MemberInvoiceOverviewService, "get_estimated_payments", autospec=True)
    def test_getOverview_creditInAnOverPeriod_isShownAsPreview(
        self, mock_get_estimated_payments
    ):
        credit = MemberCreditFactory.create(
            member=self.member,
            due_date=datetime.date(year=2025, month=12, day=15),
            amount=Decimal("10.00"),
            comment="Joker eingesetzt",
            source="Joker",
            settled_on=datetime.datetime(2025, 12, 10, tzinfo=datetime.timezone.utc),
        )
        credit.payout_payment = PaymentFactory.create(
            mandate_ref=self.mandate_ref,
            amount=Decimal("-10.00"),
            due_date=credit.due_date,
            type=PAYMENT_TYPE_CREDIT_PAYOUT,
            transaction=None,
        )
        credit.save(update_fields=["payout_payment", "updated_at"])

        mock_get_estimated_payments.return_value = []
        overview = MemberInvoiceOverviewService.get_overview(
            member=self.member, cache={}
        )

        past_block = overview["past_periods"][0]
        credit_rows = [
            row
            for row in past_block["rows"]
            if row["purpose"] == INVOICE_PURPOSE_CREDITS
        ]
        self.assertEqual(1, len(credit_rows))
        self.assertTrue(credit_rows[0]["is_preview"])
        self.assertEqual(
            datetime.date(year=2025, month=12, day=1), credit_rows[0]["period_start"]
        )
        self.assertEqual(
            reverse(
                "invoice:invoice_potential_preview",
                args=[self.member.id, INVOICE_PURPOSE_CREDITS, "2025-12-01"],
            ),
            credit_rows[0]["url"],
        )

    @patch.object(MemberInvoiceOverviewService, "get_estimated_payments", autospec=True)
    def test_buildPreviewInvoice_returnsAnUnsavedInvoiceWithTheEstimatedPositions(
        self, mock_get_estimated_payments
    ):
        mock_get_estimated_payments.return_value = [
            self.build_estimated_payment(datetime.date(2026, 2, 1))
        ]
        invoice, items = MemberInvoiceOverviewService.build_preview_invoice(
            member=self.member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=datetime.date(year=2026, month=2, day=1),
            cache={},
        )

        # TapirModel assigns the id in __init__, so pk is set before a save: _state.adding is what
        # says the preview invoice is not stored yet.
        self.assertTrue(invoice._state.adding)
        self.assertEqual(
            (
                datetime.date(year=2026, month=2, day=1),
                datetime.date(year=2026, month=2, day=28),
            ),
            (invoice.period_start, invoice.period_end),
        )
        self.assertEqual(1, len(items))
        self.assertEqual(Decimal("107.00"), items[0].amount_gross)

    def test_buildPreviewInvoice_invoiceExists_returnsNothingToPreview(self):
        Invoice.objects.create(
            member=self.member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=datetime.date(year=2026, month=2, day=1),
            period_end=datetime.date(year=2026, month=2, day=28),
            invoice_date=datetime.date(year=2026, month=2, day=1),
            number="RE-20260002",
        )

        invoice, items = MemberInvoiceOverviewService.build_preview_invoice(
            member=self.member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=datetime.date(year=2026, month=2, day=1),
            cache={},
        )

        self.assertIsNone(invoice)
        self.assertEqual([], items)

    def test_getEstimatedPayments_withoutGrowingPeriods_returnsNothing(self):
        self.assertEqual(
            [],
            MemberInvoiceOverviewService.get_estimated_payments(
                member=self.member, growing_periods=[], cache={}
            ),
        )
