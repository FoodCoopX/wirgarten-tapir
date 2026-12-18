"""The admin invoice list API: the rows of "Rechnungen" and "Gutschriften"."""

import datetime
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.models import Payment
from tapir.wirgarten.tests.factories import (
    MandateReferenceFactory,
    MemberFactory,
    PaymentFactory,
    ProductTypeFactory,
)


class TestInvoiceAdminListApiViewGet(InvoiceViewsTestBase):
    def _get(self, url_name: str, **params):
        return self.client.get(reverse(url_name), {"limit": 50, "offset": 0, **params})

    @staticmethod
    def _rows(response) -> list[dict]:
        return response.json()["results"]

    def test_get_asAdmin_filtersByMonthOfAnyYear(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.build_invoice(
            number="RE-20260002", period_start=datetime.date(year=2026, month=2, day=1)
        )
        self.build_invoice(
            number="RE-20250003", period_start=datetime.date(year=2025, month=1, day=1)
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("invoice:invoice_admin_list_api", month=1)

        self.assertStatusCode(response, 200)
        self.assertCountEqual(
            ["RE-20260001", "RE-20250003"],
            [row["number"] for row in self._rows(response)],
        )

    def test_get_asAdmin_filtersByYear(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.build_invoice(
            number="RE-20250003", period_start=datetime.date(year=2025, month=1, day=1)
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("invoice:invoice_admin_list_api", year=2026)

        self.assertStatusCode(response, 200)
        self.assertEqual(
            ["RE-20260001"], [row["number"] for row in self._rows(response)]
        )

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

        response = self._get("invoice:invoice_admin_list_api", o="-item_count")

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [two_items.id, one_item.id],
            [row["invoice_id"] for row in self._rows(response)],
        )

    def test_get_asAdmin_invoicesTab_showsOnlyTheInvoicesAndTheirAmount(self):
        invoice = self.build_invoice(number="RE-A")
        self.build_invoice(
            number="GU-A", document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("invoice:invoice_admin_list_api")

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [invoice.id], [row["invoice_id"] for row in self._rows(response)]
        )
        row = self._rows(response)[0]
        self.assertEqual("107.00", row["invoice_amount"])
        self.assertIsNone(row["credit_note_amount"])
        self.assertFalse(row["is_credit_note"])

    def test_get_asAdmin_creditNotesTab_showsOnlyTheCreditNotesAndTheirAmount(self):
        self.build_invoice(number="RE-A")
        credit_note = self.build_invoice(
            number="GU-A", document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        credit_note.items.update(
            amount_net=Decimal("-107.00"), amount_gross=Decimal("-107.00")
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("invoice:invoice_credit_note_admin_list_api")

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [credit_note.id], [row["invoice_id"] for row in self._rows(response)]
        )
        row = self._rows(response)[0]
        self.assertIsNone(row["invoice_amount"])
        self.assertEqual("107.00", row["credit_note_amount"])
        self.assertTrue(row["is_credit_note"])

    def test_get_asAdmin_unitPriceGross_followsTheNetUnitPrice(self):
        invoice = self.build_invoice()
        InvoiceItem.objects.filter(invoice=invoice).update(
            quantity=Decimal("6.00"),
            unit_price_net=Decimal("33.33"),
            amount_net=Decimal("200.00"),
            amount_gross=Decimal("214.00"),
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("invoice:invoice_admin_list_api")

        self.assertStatusCode(response, 200)
        row = self._rows(response)[0]
        self.assertEqual("35.66", row["items"][0]["unit_price_gross"])

    def test_get_asAdmin_filtersByCancelledStatus(self):
        cancelled_invoice = self.build_invoice(number="RE-CANCELLED")
        cancelled_invoice.status = INVOICE_STATUS_CANCELLED
        cancelled_invoice.save(update_fields=["status"])
        self.build_invoice(number="RE-SENT", status=INVOICE_STATUS_SENT)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get(
            "invoice:invoice_admin_list_api", status=INVOICE_STATUS_CANCELLED
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [cancelled_invoice.id],
            [row["invoice_id"] for row in self._rows(response)],
        )

    def test_get_asAdmin_setsTheActionFlags(self):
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

        response = self._get("invoice:invoice_admin_list_api")

        self.assertStatusCode(response, 200)
        rows = {row["invoice_id"]: row for row in self._rows(response)}
        created_row = rows[created_invoice.id]
        self.assertTrue(created_row["deletable"])
        self.assertTrue(created_row["cancellable"])
        self.assertFalse(created_row["reissuable"])
        self.assertFalse(created_row["has_credit_note"])
        sent_row = rows[sent_invoice.id]
        self.assertFalse(sent_row["deletable"])
        self.assertTrue(sent_row["cancellable"])
        credited_row = rows[credited_invoice.id]
        self.assertFalse(credited_row["deletable"])
        self.assertFalse(credited_row["cancellable"])
        self.assertFalse(credited_row["reissuable"])
        self.assertTrue(credited_row["has_credit_note"])
        cancelled_row = rows[cancelled_invoice.id]
        self.assertTrue(cancelled_row["deletable"])
        self.assertFalse(cancelled_row["cancellable"])
        self.assertTrue(rows[reissuable_invoice.id]["reissuable"])

    def test_get_asAdmin_linksThePositionsToThePaymentsAndTheContracts(self):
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

        response = self._get("invoice:invoice_admin_list_api")

        self.assertStatusCode(response, 200)
        row = self._rows(response)[0]
        payments_url = row["items"][0]["payments_url"]
        self.assertIn(reverse("payments:payment_list"), payments_url)
        self.assertIn(f"member={member.id}", payments_url)
        self.assertIn(f"type={product_type.name}", payments_url)
        self.assertIn(f"month={invoice.period_start.month}", payments_url)
        contract_url = row["contract_links"][0]["url"]
        self.assertIn(reverse("wirgarten:subscription_list"), contract_url)
        self.assertIn(f"product__type={product_type.id}", contract_url)

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self._get("invoice:invoice_admin_list_api")

        self.assertStatusCode(response, 403)
