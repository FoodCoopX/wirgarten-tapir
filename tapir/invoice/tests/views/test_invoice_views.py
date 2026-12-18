"""Member and admin access to invoices.

Covers the two access paths (logged in user vs. signed token), the feature flag gate, and the admin
actions. Rendering is patched where it is called, so these tests work with stored ``ExportedFile``
bytes.
"""

import datetime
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
    MemberFactory,
    PaymentFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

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

    def test_post_fromTheAdminPage_cancelsTheInvoice(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT, sent_at=timezone.now())
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_admin_list_api"), {"limit": 50, "offset": 0}
        )

        self.assertStatusCode(response, 200)
        # The admin page offers the action because the API marks the row as cancellable.
        self.assertTrue(response.json()["results"][0]["cancellable"])

        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[invoice.id]),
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
