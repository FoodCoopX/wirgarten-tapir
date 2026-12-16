"""Member and admin access to invoices.

Covers the two access paths (logged in user vs. signed token), the feature flag gate, and the admin
actions. Rendering is patched where it is called, so these tests work with stored ``ExportedFile``
bytes.
"""

import datetime
import re
from decimal import Decimal
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_DRAFT,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.filters import InvoiceFilter
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services import invoice_download_token_service as token_service
from tapir.invoice.services.invoice_cancellation_service import (
    CANCEL_BLOCK_REASON_CANCELLED,
    CANCEL_BLOCK_REASON_HAS_CREDIT_NOTE,
    DELETE_BLOCK_REASON_CREDIT_NOTE,
    DELETE_BLOCK_REASON_SENT,
)
from tapir.invoice.services.invoice_download_token_service import build_download_token
from tapir.invoice.services.invoice_pdf_renderer import InvoicePdfRenderer
from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.invoice.services.invoice_reissue_service import (
    InvoiceReissueBlocked,
    InvoiceReissueService,
    REISSUE_BLOCK_REASON_PURPOSE_CONFLICT,
)
from tapir.payments.config import (
    CREDIT_SOURCE_CANCELLATION,
    PAYMENT_TYPE_CREDIT_PAYOUT,
)
from tapir.payments.models import MemberCredit
from tapir.wirgarten.models import ExportedFile, Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MandateReferenceFactory,
    MemberFactory,
    PaymentFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone

PDF_BYTES = b"%PDF-1.4 an invoice"


class InvoiceViewsTestBase(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)

    def build_invoice(
        self,
        member=None,
        number="RE-20260001",
        period_start=datetime.date(year=2026, month=1, day=1),
        document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
        with_pdf=True,
        status=INVOICE_STATUS_DRAFT,
        sent_at=None,
    ) -> Invoice:
        invoice = Invoice.objects.create(
            member=member or MemberFactory.create(),
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            document_type=document_type,
            period_start=period_start,
            period_end=period_start.replace(day=28),
            invoice_date=period_start,
            number=number,
            status=status,
            sent_at=sent_at,
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name="Ernteanteil",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("100.00"),
            tax_rate=Decimal("7.00"),
            amount_net=Decimal("100.00"),
            amount_gross=Decimal("107.00"),
        )
        if with_pdf:
            invoice.pdf_file = ExportedFile.objects.create(
                name=f"{number}.pdf", type=ExportedFile.FileType.PDF, file=PDF_BYTES
            )
            invoice.save(update_fields=["pdf_file"])
        return invoice


class TestInvoiceFeatureFlag(InvoiceViewsTestBase):
    def setUp(self):
        super().setUp()
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)
        self.member = MemberFactory.create(is_superuser=True)
        self.client.force_login(self.member)
        self.invoice = self.build_invoice(member=self.member)

    def test_everyInvoiceEndpoint_featureFlagOff_returns404(self):
        urls = [
            reverse("invoice:invoice_list"),
            reverse("invoice:invoice_admin_list"),
            reverse("invoice:invoice_download", args=[self.invoice.id]),
            reverse("invoice:invoice_preview", args=[self.invoice.id]),
            reverse(
                "invoice:invoice_potential_preview",
                args=[self.member.id, INVOICE_PURPOSE_PRODUCT_CONTRACTS, "2026-02-01"],
            ),
            reverse("invoice:invoice_export_csv"),
            reverse("invoice:invoice_month_zip"),
            reverse("invoice:invoice_api_list"),
            reverse("invoice:invoice_reconciliation"),
            reverse("invoice:invoice_send", args=[self.invoice.id]),
            reverse(
                "invoice:invoice_token_download",
                args=[build_download_token(self.invoice)],
            ),
        ]

        for url in urls:
            with self.subTest(url=url):
                self.assertStatusCode(self.client.get(url), 404)

    def test_cancel_featureFlagOff_returns404(self):
        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[self.invoice.id])
        )

        self.assertStatusCode(response, 404)

    def test_reissue_featureFlagOff_returns404(self):
        response = self.client.post(
            reverse("invoice:invoice_reissue", args=[self.invoice.id])
        )

        self.assertStatusCode(response, 404)


class TestInvoiceReconciliationFlag(InvoiceViewsTestBase):
    def setUp(self):
        super().setUp()
        self._set_parameter(ParameterKeys.INVOICE_RECONCILIATION_ENABLED, False)
        self.client.force_login(MemberFactory.create(is_superuser=True))

    def test_flagOff_returns404(self):
        response = self.client.get(reverse("invoice:invoice_reconciliation"))

        self.assertStatusCode(response, 404)

    def test_flagOn_returns200(self):
        self._set_parameter(ParameterKeys.INVOICE_RECONCILIATION_ENABLED, True)

        response = self.client.get(reverse("invoice:invoice_reconciliation"))

        self.assertStatusCode(response, 200)


class TestInvoiceReconciliationView(InvoiceViewsTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(MemberFactory.create(is_superuser=True))

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("invoice:invoice_reconciliation"))

        self.assertStatusCode(response, 403)

    def test_get_onlyMismatches_skipsMatchingMembers(self):
        matching_member = MemberFactory.create()
        self.build_invoice(member=matching_member)
        PaymentFactory.create(
            mandate_ref__member=matching_member, amount=Decimal("107.00")
        )
        mismatching_member = MemberFactory.create()
        self.build_invoice(member=mismatching_member, number="RE-20260002")

        response = self.client.get(
            reverse("invoice:invoice_reconciliation"), {"only_mismatches": "1"}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [mismatching_member.id],
            [row["member"].id for row in response.context["rows"]],
        )

    def test_get_period_filtersTheRows(self):
        period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )
        in_period = MemberFactory.create()
        self.build_invoice(member=in_period)
        out_of_period = MemberFactory.create()
        self.build_invoice(
            member=out_of_period,
            number="RE-20250003",
            period_start=datetime.date(year=2025, month=1, day=1),
        )

        response = self.client.get(
            reverse("invoice:invoice_reconciliation"), {"period": period.id}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [in_period.id], [row["member"].id for row in response.context["rows"]]
        )

    def test_get_totals_sumTheRows(self):
        self.build_invoice()

        response = self.client.get(reverse("invoice:invoice_reconciliation"))

        self.assertStatusCode(response, 200)
        self.assertEqual(
            Decimal("107.00"), response.context["totals"]["invoices_total"]
        )
        self.assertEqual(Decimal("107.00"), response.context["totals"]["difference"])

    def test_get_unknownPeriod_returns404(self):
        response = self.client.get(
            reverse("invoice:invoice_reconciliation"), {"period": "does-not-exist"}
        )

        self.assertStatusCode(response, 404)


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

    def test_get_invoiceEnabled_showsTheInvoiceCardInsteadOfThePaymentsCard(self):
        with patch.object(
            MemberInvoiceOverviewService,
            "get_estimated_payments",
            return_value=[],
        ):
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


class TestInvoiceDownloadView(InvoiceViewsTestBase):
    def test_get_ownInvoice_returnsPdf(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)
        self.assertEqual("application/pdf", response["Content-Type"])
        self.assertEqual(PDF_BYTES, b"".join(response.streaming_content))

    def test_get_cancelledInvoice_returnsPdf(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member, status=INVOICE_STATUS_CANCELLED)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(PDF_BYTES, b"".join(response.streaming_content))

    def test_get_ownInvoice_membersMayNotSeePayments_returns403(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member)
        self._set_parameter(ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, False)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)

    def test_get_foreignInvoiceAsMember_returns403(self):
        invoice = self.build_invoice(MemberFactory.create())
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)

    def test_get_foreignInvoiceAsAdmin_returnsPdf(self):
        invoice = self.build_invoice(MemberFactory.create())
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_download", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)

    def test_get_invoiceWithoutPdf_attemptsToRenderOnce(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member, with_pdf=False)
        self.client.force_login(member)

        with patch.object(
            InvoicePdfRenderer, "render_invoice", autospec=True
        ) as render:
            response = self.client.get(
                reverse("invoice:invoice_download", args=[invoice.id])
            )

        # The renderer is mocked here, so the file is still missing and the answer stays a 404; what
        # this covers is that the download attempts the render once instead of giving up first.
        render.assert_called_once()
        self.assertNotIn("with_zugferd", render.call_args.kwargs)
        self.assertStatusCode(response, 404)


class TestInvoiceTokenDownloadView(InvoiceViewsTestBase):
    def test_get_validToken_returnsPdfWithoutLogin(self):
        invoice = self.build_invoice()

        response = self.client.get(
            reverse(
                "invoice:invoice_token_download", args=[build_download_token(invoice)]
            )
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(PDF_BYTES, b"".join(response.streaming_content))

    def test_get_expiredToken_returnsHintInsteadOfPdf(self):
        invoice = self.build_invoice()
        token = build_download_token(invoice)

        # The age arithmetic is Django's; what this covers is that an expired token delivers the
        # hint page instead of the PDF.
        with patch.object(token_service, "TOKEN_MAX_AGE_SECONDS", -1):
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


class TestInvoiceAdminListView(InvoiceViewsTestBase):
    def test_get_asAdmin_filtersByMonthOfAnyYear(self):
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
            {"month": "1"},
        )

        self.assertStatusCode(response, 200)
        self.assertCountEqual(
            ["RE-20260001", "RE-20250003"],
            [row["invoice"].number for row in response.context["invoice_rows"]],
        )

    def test_get_asAdmin_filtersByYear(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.build_invoice(
            number="RE-20250003", period_start=datetime.date(year=2025, month=1, day=1)
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_admin_list"), {"year": "2026"}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            ["RE-20260001"],
            [row["invoice"].number for row in response.context["invoice_rows"]],
        )

    def test_get_asAdmin_yearDropdown_offersOnlyTheYearsThatOccur(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.build_invoice(
            number="RE-20250003", period_start=datetime.date(year=2025, month=1, day=1)
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        # The year dropdown is built from the data, newest first, and only offers years that occur.
        choices = dict(response.context["filter"].filters["year"].extra["choices"])
        self.assertEqual([2026, 2025], list(choices.keys()))

    def test_get_asAdmin_emailIsNotASortOption(self):
        self.build_invoice(member=MemberFactory.create(email="a@example.com"))
        self.build_invoice(
            member=MemberFactory.create(email="b@example.com"),
            number="RE-20260002",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        choices = dict(response.context["filter"].filters["o"].extra["choices"])
        # The email column and its sort option have been removed from the invoice list.
        self.assertNotIn("member__email", choices)
        # Without a sort the default ordering applies: both invoices are listed.
        self.assertEqual(2, response.context["invoice_count"])

    def test_get_asAdmin_sortsByItemCount(self):
        one_item = self.build_invoice()
        two_items = self.build_invoice(number="RE-20260002")
        InvoiceItem.objects.create(
            invoice=two_items,
            product_name="Zweite Position",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("10.00"),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal("10.00"),
            amount_gross=Decimal("10.00"),
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_admin_list"), {"o": "-item_count"}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [two_items, one_item],
            [row["invoice"] for row in response.context["invoice_rows"]],
        )

    def test_get_asAdmin_everySortHeaderHasAnOrderingChoice(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        choices = dict(response.context["filter"].filters["o"].extra["choices"])
        headers = re.findall(r'data-sort="([^"]+)"', response.content.decode())
        self.assertTrue(headers)
        for header in headers:
            self.assertIn(header, choices)

    def test_monthChoices_areGerman(self):
        choices = dict(InvoiceFilter.base_filters["month"].extra["choices"])

        self.assertEqual("Januar", str(choices[1]))
        self.assertEqual("Dezember", str(choices[12]))

    def test_get_asAdmin_showsTheDocumentStatusAndThePageName(self):
        sent_invoice = self.build_invoice(number="RE-STATUS-SENT")
        sent_invoice.status = INVOICE_STATUS_SENT
        sent_invoice.sent_at = datetime.datetime(
            year=2026, month=1, day=2, tzinfo=datetime.timezone.utc
        )
        sent_invoice.save(update_fields=["status", "sent_at"])
        created_invoice = self.build_invoice(number="RE-STATUS-CREATED")
        created_invoice.status = INVOICE_STATUS_CREATED
        created_invoice.save(update_fields=["status"])
        cancelled_invoice = self.build_invoice(number="RE-STATUS-CANCELLED")
        cancelled_invoice.status = INVOICE_STATUS_CANCELLED
        cancelled_invoice.save(update_fields=["status"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        self.assertIn("Versendet", content)
        self.assertIn("Erstellt", content)
        self.assertIn("Storniert", content)
        # The invoices tab is a separate page: its title no longer mentions the credit notes.
        self.assertIn("Rechnungen - ", content)
        self.assertIn(">Finanzen<", content)
        self.assertRegex(
            content,
            r'aria-current="page"\s+href="[^"]+">\s*<span[^>]*>[^<]*</span>\s*'
            r'<span[^>]*>Rechnungen</span>\s*</a>',
        )
        self.assertIn("02.01.2026", content)
        self.assertNotIn("{%", content)

    def test_get_asAdmin_filtersByDocumentType(self):
        self.build_invoice(number="RE-A")
        credit_note = self.build_invoice(
            number="GU-A", document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_admin_list"),
            {"document_type": INVOICE_DOCUMENT_TYPE_CREDIT_NOTE},
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [credit_note],
            [row["invoice"] for row in response.context["invoice_rows"]],
        )
        choices = dict(
            response.context["filter"].filters["document_type"].extra["choices"]
        )
        self.assertEqual(
            {
                INVOICE_DOCUMENT_TYPE_INVOICE: "Rechnung",
                INVOICE_DOCUMENT_TYPE_CREDIT_NOTE: "Gutschrift",
            },
            choices,
        )

    def test_get_asAdmin_invoicesTab_showsOnlyTheInvoicesAndTheirColumn(self):
        invoice = self.build_invoice(number="RE-A")
        self.build_invoice(
            number="GU-A", document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        # The credit note lives on its own tab: the invoices page lists only the invoice.
        self.assertEqual(
            [invoice],
            [row["invoice"] for row in response.context["invoice_rows"]],
        )
        row = response.context["invoice_rows"][0]
        self.assertEqual(Decimal("107.00"), row["invoice_amount"])
        self.assertIsNone(row["credit_note_amount"])
        content = response.content.decode()
        self.assertIn('data-sort="invoice_total"', content)
        self.assertNotIn('data-sort="credit_note_total"', content)
        self.assertNotIn("{%", content)

    def test_get_asAdmin_creditNotesTab_showsOnlyTheCreditNotesAndTheirColumn(self):
        self.build_invoice(number="RE-A")
        credit_note = self.build_invoice(
            number="GU-A", document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        credit_note.items.update(
            amount_net=Decimal("-107.00"), amount_gross=Decimal("-107.00")
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_credit_note_admin_list")
        )

        self.assertStatusCode(response, 200)
        # The invoice lives on its own tab: the credit notes page lists only the credit note.
        self.assertEqual(
            [credit_note],
            [row["invoice"] for row in response.context["invoice_rows"]],
        )
        row = response.context["invoice_rows"][0]
        self.assertIsNone(row["invoice_amount"])
        self.assertEqual(Decimal("107.00"), row["credit_note_amount"])
        content = response.content.decode()
        self.assertIn('data-sort="credit_note_total"', content)
        self.assertNotIn('data-sort="invoice_total"', content)
        self.assertNotIn("{%", content)

    def test_get_asAdmin_unitPriceGross_followsTheNetUnitPrice(self):
        invoice = self.build_invoice()
        InvoiceItem.objects.filter(invoice=invoice).update(
            quantity=Decimal("6.00"),
            unit_price_net=Decimal("33.33"),
            amount_net=Decimal("200.00"),
            amount_gross=Decimal("214.00"),
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        row = response.context["invoice_rows"][0]
        self.assertEqual(Decimal("35.66"), row["items"][0]["unit_price_gross"])

    def test_get_asAdmin_filterOffersOnlyUsedStatuses(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        choices = dict(response.context["filter"].filters["status"].extra["choices"])
        self.assertEqual(
            {
                INVOICE_STATUS_CANCELLED: "Storniert",
                INVOICE_STATUS_CREATED: "Erstellt",
                INVOICE_STATUS_SENT: "Versendet",
            },
            choices,
        )
        self.assertNotIn(INVOICE_STATUS_DRAFT, choices)

    def test_get_asAdmin_filtersByCancelledStatus(self):
        cancelled_invoice = self.build_invoice(number="RE-CANCELLED")
        cancelled_invoice.status = INVOICE_STATUS_CANCELLED
        cancelled_invoice.save(update_fields=["status"])
        self.build_invoice(number="RE-SENT", status=INVOICE_STATUS_SENT)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_admin_list"),
            {"status": INVOICE_STATUS_CANCELLED},
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [cancelled_invoice],
            [row["invoice"] for row in response.context["invoice_rows"]],
        )

    def test_get_asAdmin_setsTheActionDataAttributes(self):
        created_invoice = self.build_invoice(
            number="RE-CREATED", status=INVOICE_STATUS_CREATED
        )
        sent_invoice = self.build_invoice(
            number="RE-SENT", status=INVOICE_STATUS_SENT, sent_at=timezone.now()
        )
        credited_invoice = self.build_invoice(
            number="RE-CREDITED", status=INVOICE_STATUS_CREATED
        )
        cancelled_invoice = self.build_invoice(
            number="RE-CANCELLED", status=INVOICE_STATUS_CANCELLED
        )
        reissuable_invoice = self.build_invoice(
            number="RE-REISSUABLE", status=INVOICE_STATUS_CREATED
        )
        payment = PaymentFactory.create(
            mandate_ref__member=reissuable_invoice.member,
            transaction=None,
            status=Payment.PaymentStatus.OPEN,
        )
        reissuable_invoice.items.update(payment=payment)
        Invoice.objects.create(
            member=credited_invoice.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=credited_invoice,
            period_start=credited_invoice.period_start,
            period_end=credited_invoice.period_end,
            invoice_date=credited_invoice.invoice_date,
            number="GU-20260001",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        created_row = self._get_invoice_row(content, created_invoice)
        self.assertIn('data-deletable="true"', created_row)
        self.assertIn('data-cancellable="true"', created_row)
        self.assertIn('data-reissuable="false"', created_row)
        self.assertIn('data-has-credit-note="false"', created_row)
        sent_row = self._get_invoice_row(content, sent_invoice)
        self.assertIn('data-deletable="false"', sent_row)
        self.assertIn('data-cancellable="true"', sent_row)
        self.assertIn('data-has-credit-note="false"', sent_row)
        credited_row = self._get_invoice_row(content, credited_invoice)
        self.assertIn('data-deletable="false"', credited_row)
        self.assertIn('data-cancellable="false"', credited_row)
        self.assertIn('data-reissuable="false"', credited_row)
        self.assertIn('data-has-credit-note="true"', credited_row)
        cancelled_row = self._get_invoice_row(content, cancelled_invoice)
        self.assertIn('data-deletable="true"', cancelled_row)
        self.assertIn('data-cancellable="false"', cancelled_row)
        reissuable_row = self._get_invoice_row(content, reissuable_invoice)
        self.assertIn('data-reissuable="true"', reissuable_row)
        self.assertIn('id="invoice-action-modal"', content)
        self.assertNotIn("Storno-Gutschrift automatisch erzeugen?", content)

    def _get_invoice_row(self, content: str, invoice: Invoice) -> str:
        # The list has no per-row checkboxes: a row is selected by clicking it, and its action
        # permissions are read from the data attributes on the ``<tr>``.
        match = re.search(
            rf'<tr[^>]*data-invoice-id="{re.escape(invoice.id)}"[^>]*>', content
        )
        self.assertIsNotNone(match)
        return match.group(0)

    def test_get_asAdmin_everyHeaderIsSortable(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        head = content.split("<thead", 1)[1].split("</thead>", 1)[0]
        headers = re.findall(r"<th([^>]*)>(.*?)</th>", head, re.S)
        unsortable = [
            re.sub(r"<[^>]+>", "", cell).strip()
            for attributes, cell in headers
            if re.sub(r"<[^>]+>", "", cell).strip() and "data-sort=" not in attributes
        ]
        self.assertEqual([], unsortable)

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 403)

    def test_get_asAdmin_linksThePositionsToThePaymentsAndTheContractsToTheirOwnColumn(
        self,
    ):
        member = MemberFactory.create()
        product_type = ProductTypeFactory.create(name="Ernteanteile")
        mandate_reference = MandateReferenceFactory.create(member=member)
        payment = PaymentFactory.create(
            mandate_ref=mandate_reference,
            type=product_type.name,
            amount=Decimal("12.50"),
        )
        invoice = self.build_invoice(member=member)
        invoice.items.update(payment=payment)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        row = response.context["invoice_rows"][0]
        # The position links to the payments behind it, filtered by member, period and type.
        payments_url = row["items"][0]["payments_url"]
        self.assertIn(reverse("payments:payment_list"), payments_url)
        self.assertIn(f"member={member.id}", payments_url)
        self.assertIn(f"type={product_type.name}", payments_url)
        self.assertIn(f"month={invoice.period_start.month}", payments_url)
        # The contract list has its own column, filtered by member and product type.
        contract_url = row["contract_links"][0]["url"]
        self.assertIn(reverse("wirgarten:subscription_list"), contract_url)
        self.assertIn(f"product__type={product_type.id}", contract_url)
        # The list pages like the payments list.
        self.assertEqual(50, response.context["paginator"].per_page)


class TestInvoiceListApiView(InvoiceViewsTestBase):
    def test_get_asMember_returnsOnlyOwnInvoices(self):
        member = MemberFactory.create(is_superuser=False)
        own_invoice = self.build_invoice(member=member)
        self.build_invoice(MemberFactory.create(), number="RE-20260002")
        self.client.force_login(member)

        response = self.client.get(reverse("invoice:invoice_api_list"))

        self.assertStatusCode(response, 200)
        self.assertEqual([own_invoice.id], [row["id"] for row in response.data])

    def test_get_asAdmin_seesOnlyOwnInvoices(self):
        admin = MemberFactory.create(is_superuser=True)
        own_invoice = self.build_invoice(member=admin)
        self.build_invoice(MemberFactory.create(), number="RE-20260002")
        self.client.force_login(admin)

        response = self.client.get(reverse("invoice:invoice_api_list"))

        self.assertStatusCode(response, 200)
        self.assertEqual([own_invoice.id], [row["id"] for row in response.data])

    def test_get_cancelledInvoice_isStillListed(self):
        member = MemberFactory.create(is_superuser=False)
        cancelled_invoice = self.build_invoice(
            member=member, status=INVOICE_STATUS_CANCELLED
        )
        self.client.force_login(member)

        response = self.client.get(reverse("invoice:invoice_api_list"))

        self.assertStatusCode(response, 200)
        self.assertEqual([cancelled_invoice.id], [row["id"] for row in response.data])

    def test_get_memberWithoutOwnPaymentsPermission_returns403(self):
        self._set_parameter(ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, False)
        member = MemberFactory.create(is_superuser=False)
        self.build_invoice(member=member)
        self.client.force_login(member)

        response = self.client.get(reverse("invoice:invoice_api_list"))

        self.assertStatusCode(response, 403)


class TestInvoiceAdminActions(InvoiceViewsTestBase):
    def test_recreate_asAdmin_keepsTheNumberAndRendersAgain(self):
        invoice = self.build_invoice()
        self.client.force_login(MemberFactory.create(is_superuser=True))

        with patch.object(
            InvoicePdfRenderer, "render_invoice", autospec=True
        ) as render:
            response = self.client.post(
                reverse("invoice:invoice_recreate", args=[invoice.id])
            )

        self.assertStatusCode(response, 200)
        render.assert_called_once()
        invoice.refresh_from_db()
        self.assertEqual("RE-20260001", invoice.number)

    def test_recreate_afterTaxCategoryChange_keepsTheStoredItems(self):
        invoice = self.build_invoice()
        invoice.items.update(tax_category="E", tax_rate=Decimal("0"))
        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            "O",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        with patch.object(InvoicePdfRenderer, "render_invoice", autospec=True):
            response = self.client.post(
                reverse("invoice:invoice_recreate", args=[invoice.id])
            )

        self.assertStatusCode(response, 200)
        item = invoice.items.get()
        self.assertEqual("E", item.tax_category)
        self.assertEqual(Decimal("0"), item.tax_rate)

    def test_recreate_asMember_returns403(self):
        invoice = self.build_invoice()
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.post(
            reverse("invoice:invoice_recreate", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)

    def test_delete_asAdmin_removesTheInvoice(self):
        invoice = self.build_invoice()
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 204)
        self.assertFalse(Invoice.objects.filter(id=invoice.id).exists())

    def test_delete_asMember_returns403AndKeepsTheInvoice(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member)
        self.client.force_login(member)

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)
        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())

    def test_delete_cancelledNotSentInvoice_returns204(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CANCELLED)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 204)
        self.assertFalse(Invoice.objects.filter(id=invoice.id).exists())

    def test_delete_cancelledSentInvoice_returns409AndKeepsTheInvoice(self):
        invoice = self.build_invoice(
            status=INVOICE_STATUS_CANCELLED, sent_at=timezone.now()
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": DELETE_BLOCK_REASON_SENT}, response.json())
        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())

    def test_delete_createdInvoiceWithoutCreditNote_removesTheInvoice(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 204)
        self.assertFalse(Invoice.objects.filter(id=invoice.id).exists())

    def test_delete_sentInvoice_returns409AndKeepsTheInvoice(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT, sent_at=timezone.now())
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": DELETE_BLOCK_REASON_SENT}, response.json())
        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())

    def test_delete_withReferencingCreditNote_returns409AndKeepsBoth(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)
        credit_note = Invoice.objects.create(
            member=invoice.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=invoice,
            period_start=invoice.period_start,
            period_end=invoice.period_end,
            invoice_date=invoice.invoice_date,
            number="GU-20260001",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": DELETE_BLOCK_REASON_CREDIT_NOTE}, response.json())
        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())
        self.assertTrue(Invoice.objects.filter(id=credit_note.id).exists())

    def test_cancelEndpoint_fromTheAdminPage_cancelsTheInvoice(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT, sent_at=timezone.now())
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        cancel_url_template = reverse("invoice:invoice_cancel", args=["INVOICE_ID"])
        self.assertIn(cancel_url_template, content)
        self.assertIn(reverse("invoice:invoice_reissue", args=["INVOICE_ID"]), content)
        self.assertIn('id="invoice-action-modal"', content)
        self.assertNotIn("Storno-Gutschrift automatisch erzeugen?", content)

        response = self.client.post(
            cancel_url_template.replace("INVOICE_ID", invoice.id),
            {"create_credit_note": "true"},
        )

        self.assertStatusCode(response, 200)
        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertEqual(1, invoice.credit_notes.count())

    def test_delete_exportedPayment_returns409AndKeepsBoth(self):
        invoice = self.build_invoice(
            number="RE-DELETE-EXPORTED", status=INVOICE_STATUS_CREATED
        )
        payment = PaymentFactory.create(
            mandate_ref__member=invoice.member, amount=Decimal("107.00")
        )
        invoice.items.update(payment=payment)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": "invoice_payment_exported"}, response.json())
        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())
        self.assertTrue(Payment.objects.filter(id=payment.id).exists())

    def test_delete_unexportedPayment_returns204AndDeletesBoth(self):
        invoice = self.build_invoice(
            number="RE-DELETE-UNEXPORTED", status=INVOICE_STATUS_CREATED
        )
        payment = PaymentFactory.create(
            mandate_ref__member=invoice.member,
            amount=Decimal("107.00"),
            transaction=None,
            status=Payment.PaymentStatus.OPEN,
        )
        invoice.items.update(payment=payment)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 204)
        self.assertFalse(Invoice.objects.filter(id=invoice.id).exists())
        self.assertFalse(Payment.objects.filter(id=payment.id).exists())


class TestInvoiceCancelView(InvoiceViewsTestBase):
    def test_post_default_cancelsWithoutCreditNote(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)
        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertFalse(invoice.credit_notes.exists())

    def test_post_createCreditNoteInBody_createsTheCreditNote(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id]),
            {"create_credit_note": "true"},
        )

        self.assertStatusCode(response, 200)
        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertEqual(1, invoice.credit_notes.count())

    def test_post_createCreditNoteInQuery_createsTheCreditNote(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id])
            + "?create_credit_note=true"
        )

        self.assertStatusCode(response, 200)
        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertEqual(1, invoice.credit_notes.count())

    def test_post_sentInvoice_keepsSentAt(self):
        sent_at = timezone.now()
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT, sent_at=sent_at)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)
        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertEqual(sent_at, invoice.sent_at)

    def test_post_withExistingCreditNote_returns409(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT)
        Invoice.objects.create(
            member=invoice.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=invoice,
            period_start=invoice.period_start,
            period_end=invoice.period_end,
            invoice_date=invoice.invoice_date,
            number="GU-20260001",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id])
            + "?create_credit_note=true"
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": CANCEL_BLOCK_REASON_HAS_CREDIT_NOTE}, response.json())
        invoice.refresh_from_db()
        self.assertEqual(1, invoice.credit_notes.count())
        self.assertEqual(INVOICE_STATUS_SENT, invoice.status)

    def test_post_cancelledInvoice_returns409(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CANCELLED)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": CANCEL_BLOCK_REASON_CANCELLED}, response.json())

    def test_post_creditNote_returns409(self):
        invoice = self.build_invoice()
        credit_note = Invoice.objects.create(
            member=invoice.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=invoice,
            period_start=invoice.period_start,
            period_end=invoice.period_end,
            invoice_date=invoice.invoice_date,
            number="GU-20260001",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[credit_note.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": "invoice_is_credit_note"}, response.json())

    def test_post_asMember_returns403AndKeepsTheInvoice(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member, status=INVOICE_STATUS_CREATED)
        self.client.force_login(member)

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)
        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CREATED, invoice.status)

    def _make_invoice_with_payment(self, exported: bool, number: str):
        invoice = self.build_invoice(number=number, status=INVOICE_STATUS_CREATED)
        if exported:
            payment = PaymentFactory.create(
                mandate_ref__member=invoice.member,
                amount=Decimal("107.00"),
            )
        else:
            payment = PaymentFactory.create(
                mandate_ref__member=invoice.member,
                amount=Decimal("107.00"),
                transaction=None,
                status=Payment.PaymentStatus.OPEN,
            )
        invoice.items.update(payment=payment)
        return invoice, payment

    def test_post_exportedPayment_createsRefundCreditAndPayout(self):
        invoice, payment = self._make_invoice_with_payment(
            exported=True, number="RE-PAYOUT"
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id])
            + "?create_credit_note=true"
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(1, MemberCredit.objects.count())
        credit = MemberCredit.objects.get()
        self.assertEqual(CREDIT_SOURCE_CANCELLATION, credit.source)
        self.assertEqual(Decimal("107.00"), credit.amount)
        self.assertEqual(PAYMENT_TYPE_CREDIT_PAYOUT, credit.payout_payment.type)
        self.assertEqual(Decimal("-107.00"), credit.payout_payment.amount)
        self.assertTrue(Payment.objects.filter(id=payment.id).exists())

    def test_post_unexportedPayment_deletesPaymentAndCreatesNoPayout(self):
        invoice, payment = self._make_invoice_with_payment(
            exported=False, number="RE-NO-PAYOUT"
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id])
            + "?create_credit_note=true"
        )

        self.assertStatusCode(response, 200)
        self.assertFalse(Payment.objects.filter(id=payment.id).exists())
        self.assertEqual(0, MemberCredit.objects.count())

    def test_post_exportedPaymentWithoutCreditNote_returns409(self):
        invoice, payment = self._make_invoice_with_payment(
            exported=True, number="RE-NO-CREDIT-NOTE"
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual(
            {"code": "invoice_refund_requires_credit_note"}, response.json()
        )
        invoice.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CREATED, invoice.status)
        self.assertEqual(Decimal("107.00"), payment.amount)
        self.assertEqual(0, MemberCredit.objects.count())


class TestInvoiceReissueView(InvoiceViewsTestBase):
    def _make_reissuable(self, number="RE-REISSUABLE"):
        invoice = self.build_invoice(number=number, status=INVOICE_STATUS_CREATED)
        payment = PaymentFactory.create(
            mandate_ref__member=invoice.member,
            transaction=None,
            status=Payment.PaymentStatus.OPEN,
        )
        invoice.items.update(payment=payment)
        return invoice

    def test_post_asAdmin_returnsTheReplacement(self):
        invoice = self._make_reissuable()
        replacement = self.build_invoice(number="RE-REPLACEMENT")
        self.client.force_login(MemberFactory.create(is_superuser=True))

        with patch.object(InvoiceReissueService, "reissue", autospec=True) as reissue:
            reissue.return_value = (None, replacement)
            response = self.client.post(
                reverse("invoice:invoice_reissue", args=[invoice.id]),
                {"create_credit_note": "true"},
            )

        self.assertStatusCode(response, 200)
        reissue.assert_called_once()
        self.assertEqual(replacement.id, response.json()["replacement"]["id"])
        self.assertIsNone(response.json()["cancelled"])

    def test_post_asMember_returns403(self):
        invoice = self._make_reissuable()
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.post(
            reverse("invoice:invoice_reissue", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)

    def test_post_cancelledInvoice_returns409(self):
        invoice = self.build_invoice(
            number="RE-CANCELLED-REISSUE", status=INVOICE_STATUS_CANCELLED
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_reissue", args=[invoice.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": CANCEL_BLOCK_REASON_CANCELLED}, response.json())

    def test_post_creditNote_returns409(self):
        invoice = self.build_invoice(number="RE-CREDIT-REISSUE")
        credit_note = Invoice.objects.create(
            member=invoice.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=invoice,
            period_start=invoice.period_start,
            period_end=invoice.period_end,
            invoice_date=invoice.invoice_date,
            number="GU-20260002",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_reissue", args=[credit_note.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": "invoice_is_credit_note"}, response.json())

    def test_post_noPayments_returns409(self):
        invoice = self.build_invoice(number="RE-NO-PAYMENTS")
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_reissue", args=[invoice.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": "invoice_has_no_payments"}, response.json())

    def test_post_purposeConflict_returns409(self):
        invoice = self._make_reissuable(number="RE-CONFLICT")
        self.client.force_login(MemberFactory.create(is_superuser=True))

        with patch.object(InvoiceReissueService, "reissue", autospec=True) as reissue:
            reissue.side_effect = InvoiceReissueBlocked(
                REISSUE_BLOCK_REASON_PURPOSE_CONFLICT
            )
            response = self.client.post(
                reverse("invoice:invoice_reissue", args=[invoice.id])
            )

        self.assertStatusCode(response, 409)
        self.assertEqual(
            {"code": REISSUE_BLOCK_REASON_PURPOSE_CONFLICT}, response.json()
        )


class TestInvoiceExportViews(InvoiceViewsTestBase):
    def test_monthZip_asAdmin_containsTheInvoicePdf(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_month_zip"),
            {"month": "1"},
        )

        # Not assertStatusCode: the ZIP body is binary and that helper decodes it as UTF-8.
        self.assertEqual(200, response.status_code)
        self.assertEqual("application/zip", response["Content-Type"])
        self.assertIn(b"PK", b"".join(response.streaming_content))

    def test_csv_asAdmin_containsTheInvoiceNumber(self):
        self.build_invoice()
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_export_csv"))

        self.assertStatusCode(response, 200)
        self.assertIn("RE-20260001", response.content.decode())

    def test_zipAndCsv_asMember_return403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        for name in ["invoice:invoice_month_zip", "invoice:invoice_export_csv"]:
            with self.subTest(name=name):
                self.assertStatusCode(self.client.get(reverse(name)), 403)


class TestInvoicePreviewView(InvoiceViewsTestBase):
    """The inline preview of an existing invoice: a click opens the PDF instead of downloading it."""

    def test_get_ownInvoiceAsMember_isInline(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_preview", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)
        self.assertEqual("application/pdf", response["Content-Type"])
        self.assertIn("inline", response["Content-Disposition"])
        self.assertEqual(PDF_BYTES, b"".join(response.streaming_content))

    def test_get_ownInvoice_membersMayNotSeePayments_returns403(self):
        member = MemberFactory.create(is_superuser=False)
        invoice = self.build_invoice(member=member)
        self._set_parameter(ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, False)
        self.client.force_login(member)

        response = self.client.get(
            reverse("invoice:invoice_preview", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)

    def test_get_foreignInvoiceAsMember_returns403(self):
        invoice = self.build_invoice(MemberFactory.create())
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(
            reverse("invoice:invoice_preview", args=[invoice.id])
        )

        self.assertStatusCode(response, 403)

    def test_get_foreignInvoiceAsAdmin_isInline(self):
        invoice = self.build_invoice(MemberFactory.create())
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_preview", args=[invoice.id])
        )

        self.assertStatusCode(response, 200)


class TestInvoicePotentialPreviewView(InvoiceViewsTestBase):
    """The preview of an invoice that does not exist yet: inline, with the VORSCHAU mark."""

    def setUp(self):
        super().setUp()
        self.member = MemberFactory.create(is_superuser=False)
        self.preview_invoice = Invoice(
            member=self.member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=datetime.date(year=2026, month=2, day=1),
            period_end=datetime.date(year=2026, month=2, day=28),
            invoice_date=datetime.date(year=2026, month=1, day=15),
            due_date=datetime.date(year=2026, month=1, day=29),
        )
        self.preview_items = [
            InvoiceItem(
                product_name="Ernteanteile",
                period_text="01.02.2026 – 28.02.2026",
                kind="product",
                quantity=Decimal("1.00"),
                unit_price_net=Decimal("100.00"),
                tax_rate=Decimal("7.00"),
                amount_net=Decimal("100.00"),
                amount_gross=Decimal("107.00"),
            )
        ]

    def preview_url(self, member=None, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS):
        return reverse(
            "invoice:invoice_potential_preview",
            args=[(member or self.member).id, purpose, "2026-02-01"],
        )

    def test_get_ownPreview_returnsThePdfInline(self):
        self.client.force_login(self.member)

        with patch.object(
            MemberInvoiceOverviewService,
            "build_preview_invoice",
            return_value=(self.preview_invoice, self.preview_items),
        ) as build_preview:
            response = self.client.get(self.preview_url())

        # Not assertStatusCode: the PDF body is binary and that helper decodes it as UTF-8.
        self.assertEqual(200, response.status_code)
        self.assertEqual("application/pdf", response["Content-Type"])
        self.assertIn("inline", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertEqual(
            (INVOICE_PURPOSE_PRODUCT_CONTRACTS, datetime.date(2026, 2, 1)),
            (
                build_preview.call_args.kwargs["purpose"],
                build_preview.call_args.kwargs["period_start"],
            ),
        )

    def test_get_foreignPreviewAsMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(self.preview_url())

        self.assertStatusCode(response, 403)

    def test_get_foreignPreviewAsAdmin_isAllowed(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        with patch.object(
            MemberInvoiceOverviewService,
            "build_preview_invoice",
            return_value=(self.preview_invoice, self.preview_items),
        ):
            response = self.client.get(self.preview_url())

        # Not assertStatusCode: the PDF body is binary and that helper decodes it as UTF-8.
        self.assertEqual(200, response.status_code)

    def test_get_noInvoiceToPreview_returns404(self):
        self.client.force_login(self.member)

        with patch.object(
            MemberInvoiceOverviewService,
            "build_preview_invoice",
            return_value=(None, []),
        ):
            response = self.client.get(self.preview_url())

        self.assertStatusCode(response, 404)

    def test_get_unknownPurpose_returns404(self):
        self.client.force_login(self.member)

        response = self.client.get(self.preview_url(purpose="not_a_purpose"))

        self.assertStatusCode(response, 404)

    def test_get_periodStartIsNotADate_returns404(self):
        self.client.force_login(self.member)

        response = self.client.get(
            reverse(
                "invoice:invoice_potential_preview",
                args=[self.member.id, INVOICE_PURPOSE_PRODUCT_CONTRACTS, "02.01.2026"],
            )
        )

        self.assertStatusCode(response, 404)
