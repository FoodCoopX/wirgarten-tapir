from django.urls import reverse
from django.utils import timezone

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_cancellation_service import (
    CANCEL_BLOCK_REASON_CANCELLED,
    CANCEL_BLOCK_REASON_HAS_CREDIT_NOTE,
)
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceCancelViewPost(InvoiceViewsTestBase):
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

    def test_post_fromTheAdminPage_cancelsTheInvoice(self):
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
