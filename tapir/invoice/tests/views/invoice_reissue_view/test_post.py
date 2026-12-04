from unittest.mock import patch

from django.urls import reverse

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
)
from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_cancellation_service import (
    CANCEL_BLOCK_REASON_CANCELLED,
)
from tapir.invoice.services.invoice_reissue_service import (
    InvoiceReissueBlocked,
    InvoiceReissueService,
    REISSUE_BLOCK_REASON_PURPOSE_CONFLICT,
)
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.models import Payment
from tapir.wirgarten.tests.factories import MemberFactory, PaymentFactory


class TestInvoiceReissueViewPost(InvoiceViewsTestBase):
    def _make_reissuable(self, number="RE-REISSUABLE"):
        invoice = self.build_invoice(number=number, status=INVOICE_STATUS_CREATED)
        payment = PaymentFactory.create(
            mandate_ref__member=invoice.member,
            transaction=None,
            status=Payment.PaymentStatus.OPEN,
        )
        invoice.items.update(payment=payment)
        return invoice

    @patch.object(InvoiceReissueService, "reissue", autospec=True)
    def test_post_asAdmin_returnsTheReplacement(self, mock_reissue):
        invoice = self._make_reissuable()
        replacement = self.build_invoice(number="RE-REPLACEMENT")
        self.client.force_login(MemberFactory.create(is_superuser=True))
        mock_reissue.return_value = (None, replacement)

        response = self.client.post(
            reverse("invoice:invoice_reissue", args=[invoice.id]),
            {"create_credit_note": "true"},
        )

        self.assertStatusCode(response, 200)
        mock_reissue.assert_called_once()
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

    @patch.object(InvoiceReissueService, "reissue", autospec=True)
    def test_post_purposeConflict_returns409(self, mock_reissue):
        invoice = self._make_reissuable(number="RE-CONFLICT")
        self.client.force_login(MemberFactory.create(is_superuser=True))
        mock_reissue.side_effect = InvoiceReissueBlocked(
            REISSUE_BLOCK_REASON_PURPOSE_CONFLICT
        )

        response = self.client.post(
            reverse("invoice:invoice_reissue", args=[invoice.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual(
            {"code": REISSUE_BLOCK_REASON_PURPOSE_CONFLICT}, response.json()
        )
