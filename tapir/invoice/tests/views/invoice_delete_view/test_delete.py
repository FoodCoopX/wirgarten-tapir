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
    DELETE_BLOCK_REASON_CREDIT_NOTE,
    DELETE_BLOCK_REASON_SENT,
)
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceDeleteViewDelete(InvoiceViewsTestBase):
    def test_delete_asAdmin_removesTheInvoice(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)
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

    def test_delete_sentInvoice_returns409AndKeepsTheInvoice(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT, sent_at=timezone.now())
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.delete(
            reverse("invoice:invoice_delete", args=[invoice.id])
        )

        self.assertStatusCode(response, 409)
        self.assertEqual({"code": DELETE_BLOCK_REASON_SENT}, response.json())
        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())

    def test_delete_cancelledNotSentInvoice_removesTheInvoice(self):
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
