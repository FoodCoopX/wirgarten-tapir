"""The admin payments list API: the rows of "Zahlungen" and "Auszahlungen"."""

import datetime
from decimal import Decimal

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_ITEM_KIND_CREDIT,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.payments import config as payments_config
from tapir.payments.tests.factories import MemberCreditFactory
from tapir.wirgarten.models import MandateReference, Payment
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    PaymentFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestPaymentListApiView(TapirIntegrationTest):
    @classmethod
    @override_settings(DEBUG=True)
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

        # The contract links resolve the growing period of a payment, which needs one.
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2025, month=11, day=1),
            end_date=datetime.date(year=2026, month=10, day=31),
        )

    def setUp(self):
        super().setUp()
        self.member = MemberFactory.create()
        self.mandate_reference = MandateReference.objects.create(
            ref="TEST-REF-1", member=self.member, start_ts=timezone.now()
        )
        self.payment = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("12.50"),
            due_date=datetime.date(year=2026, month=1, day=15),
        )

    def _get(self, url_name: str, **params):
        return self.client.get(reverse(url_name), {"limit": 50, "offset": 0, **params})

    @staticmethod
    def _rows(response) -> list[dict]:
        return response.json()["results"]

    def _row_for(self, response, payment) -> dict:
        return next(
            row for row in self._rows(response) if row["payment_id"] == payment.id
        )

    def test_get_asAdmin_returnsThePaymentsWithCountAndSum(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("payments:payment_list_api")

        self.assertStatusCode(response, 200)
        body = response.json()
        self.assertEqual(1, body["count"])
        self.assertEqual("12.50", body["payment_sum"])
        self.assertEqual(self.payment.id, body["results"][0]["payment_id"])

    def test_get_asAdmin_paymentsPage_returnsOnlyTheDebitsAndTheirSum(self):
        credit = self.build_credit(amount=Decimal("30.00"))
        payout = self.build_payout(amount=Decimal("30.00"))
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment", "updated_at"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("payments:payment_list_api")

        self.assertStatusCode(response, 200)
        body = response.json()
        # The payout lives on its own tab: the payments page shows only the debit.
        self.assertEqual(
            [self.payment.id], [row["payment_id"] for row in body["results"]]
        )
        self.assertEqual(1, body["count"])
        self.assertEqual("12.50", body["payment_sum"])
        self.assertEqual("0.00", body["payout_sum"])

    def test_get_asAdmin_payoutsPage_returnsOnlyThePayoutsAndTheirSum(self):
        credit = self.build_credit(amount=Decimal("30.00"))
        payout = self.build_payout(amount=Decimal("30.00"))
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment", "updated_at"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("payments:payment_list_payouts_api")

        self.assertStatusCode(response, 200)
        body = response.json()
        self.assertEqual([payout.id], [row["payment_id"] for row in body["results"]])
        self.assertEqual(1, body["count"])
        self.assertEqual("0.00", body["payment_sum"])
        self.assertEqual("30.00", body["payout_sum"])
        row = self._row_for(response, payout)
        self.assertEqual(credit.id, row["credit"]["id"])
        self.assertEqual("Joker-Gutschrift", row["purpose"])
        self.assertEqual("Kommentar zur Gutschrift", row["comment"])
        # Without a credit note the payout amount is still the credit amount.
        self.assertEqual("30.00", row["credit_total"])

    def test_get_asAdmin_searchFindsCreditsByPurposeAndComment(self):
        credit = self.build_credit(
            amount=Decimal("30.00"),
            purpose="Sonderfall Suche",
            comment="Kommentar Suche",
        )
        payout = self.build_payout(amount=Decimal("30.00"))
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment", "updated_at"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        # A credit is paid out, so its purpose and comment belong to the payouts tab.
        response = self._get("payments:payment_list_payouts_api", search="Sonderfall")

        self.assertStatusCode(response, 200)
        self.assertEqual(1, response.json()["count"])

    def test_get_asAdmin_memberFilter_showsOnlyThatMember(self):
        other_member = MemberFactory.create()
        other_reference = MandateReference.objects.create(
            ref="TEST-REF-2", member=other_member, start_ts=timezone.now()
        )
        PaymentFactory.create(mandate_ref=other_reference, amount=Decimal("3.00"))
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("payments:payment_list_api", member=self.member.id)

        self.assertStatusCode(response, 200)
        self.assertEqual(1, response.json()["count"])
        self.assertEqual("12.50", response.json()["payment_sum"])

    def test_get_asAdmin_typeFilter_showsOnlyThatType(self):
        second_reference = MandateReference.objects.create(
            ref="TEST-REF-3", member=self.member, start_ts=timezone.now()
        )
        PaymentFactory.create(
            mandate_ref=second_reference,
            amount=Decimal("4.00"),
            type="Wartezeit-Gutschrift",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("payments:payment_list_api", type="Wartezeit-Gutschrift")

        self.assertStatusCode(response, 200)
        self.assertEqual(1, response.json()["count"])
        self.assertEqual("4.00", response.json()["payment_sum"])

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self._get("payments:payment_list_api")

        self.assertStatusCode(response, 403)

    def build_credit(
        self,
        amount: Decimal,
        purpose: str = "Joker-Gutschrift",
        comment: str = "Kommentar zur Gutschrift",
    ):
        return MemberCreditFactory.create(
            member=self.member,
            due_date=datetime.date(year=2026, month=1, day=10),
            amount=amount,
            purpose=purpose,
            comment=comment,
        )

    def build_payout(self, amount: Decimal):
        return PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=-amount,
            due_date=datetime.date(year=2026, month=1, day=10),
            status=Payment.PaymentStatus.OPEN,
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )

    def build_invoice_for_payment(self, payment, amount: Decimal) -> Invoice:
        invoice = Invoice.objects.create(
            member=self.member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            period_start=datetime.date(year=2026, month=1, day=1),
            period_end=datetime.date(year=2026, month=1, day=31),
            invoice_date=datetime.date(year=2026, month=1, day=1),
            number=f"RE-{payment.id}",
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            payment=payment,
            product_name="Ernteanteile",
            quantity=Decimal("1.00"),
            unit_price_net=amount,
            tax_rate=Decimal("0.00"),
            amount_net=amount,
            amount_gross=amount,
        )
        return invoice

    def build_credit_note(self, credit, payment=None) -> Invoice:
        invoice = Invoice.objects.create(
            member=self.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            period_start=credit.due_date.replace(day=1),
            period_end=credit.due_date,
            invoice_date=credit.due_date,
            number=f"GU-{credit.id}",
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            payment=payment,
            member_credit=credit,
            product_name="Gutschrift",
            kind=INVOICE_ITEM_KIND_CREDIT,
            quantity=Decimal("1.00"),
            unit_price_net=-credit.amount,
            tax_rate=Decimal("0.00"),
            amount_net=-credit.amount,
            amount_gross=-credit.amount,
        )
        return invoice

    def test_get_asAdmin_payoutShowsItsCreditNoteAndNoInvoice(self):
        credit = self.build_credit(amount=Decimal("30.00"))
        credit.settled_on = timezone.now()
        credit.save(update_fields=["settled_on"])
        payout = self.build_payout(amount=Decimal("30.00"))
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment"])
        credit_note = self.build_credit_note(credit=credit, payment=payout)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("payments:payment_list_payouts_api")

        self.assertStatusCode(response, 200)
        row = self._row_for(response, payout)
        # The GU position links the payout; the payout itself is not billed by a normal invoice.
        self.assertEqual([], row["invoices"])
        self.assertEqual([credit_note.id], [note["id"] for note in row["credit_notes"]])
        self.assertEqual("0.00", row["invoice_total"])
        self.assertEqual("30.00", row["credit_total"])

    def test_get_asAdmin_debitIsNotCreditedByAPayout(self):
        self.build_invoice_for_payment(payment=self.payment, amount=Decimal("12.50"))
        credit = self.build_credit(amount=Decimal("30.00"))
        credit.settled_on = timezone.now()
        credit.save(update_fields=["settled_on"])
        payout = self.build_payout(amount=Decimal("30.00"))
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment"])
        self.build_credit_note(credit=credit, payment=payout)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._get("payments:payment_list_api")

        self.assertStatusCode(response, 200)
        # The debit is billed in full and carries no credit; the refund has its own row.
        row = self._row_for(response, self.payment)
        self.assertEqual("12.50", row["invoice_total"])
        self.assertEqual("0.00", row["credit_total"])
        self.assertEqual([], row["credit_notes"])

    def test_get_asAdmin_showsInvoiceAndCreditTotals(self):
        payment = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("100.00"),
            due_date=datetime.date(year=2026, month=1, day=15),
            type="Ernteanteile",
            subscription_payment_range_start=datetime.date(year=2026, month=1, day=1),
            subscription_payment_range_end=datetime.date(year=2026, month=1, day=31),
        )
        self.build_invoice_for_payment(payment=payment, amount=Decimal("100.00"))
        credit = self.build_credit(amount=Decimal("30.00"))
        credit.settled_on = timezone.now()
        credit.save(update_fields=["settled_on"])
        payout = self.build_payout(amount=Decimal("30.00"))
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment"])
        self.build_credit_note(credit=credit, payment=payout)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        payments_response = self._get("payments:payment_list_api")
        payouts_response = self._get("payments:payment_list_payouts_api")

        self.assertStatusCode(payments_response, 200)
        self.assertStatusCode(payouts_response, 200)
        payments_row = self._row_for(payments_response, payment)
        self.assertEqual("100.00", payments_row["invoice_total"])
        self.assertEqual("0.00", payments_row["credit_total"])
        payout_row = self._row_for(payouts_response, payout)
        self.assertEqual("0.00", payout_row["invoice_total"])
        self.assertEqual("30.00", payout_row["credit_total"])

    def test_get_asAdmin_sortsByInvoiceNumberAndByTheComputedInvoiceTotal(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        payment_a = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("10.00"),
            due_date=datetime.date(year=2026, month=1, day=15),
            type="A",
        )
        payment_b = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("10.00"),
            due_date=datetime.date(year=2026, month=1, day=16),
            type="B",
        )
        for payment, number, amount, month in [
            (payment_a, "RE-A", Decimal("10.00"), 1),
            (payment_b, "RE-B", Decimal("20.00"), 2),
        ]:
            invoice = Invoice.objects.create(
                member=self.member,
                purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
                document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
                period_start=datetime.date(year=2026, month=month, day=1),
                period_end=datetime.date(year=2026, month=month, day=28),
                invoice_date=datetime.date(year=2026, month=month, day=1),
                number=number,
            )
            InvoiceItem.objects.create(
                invoice=invoice,
                payment=payment,
                product_name="Ernteanteile",
                quantity=Decimal("1.00"),
                unit_price_net=amount,
                tax_rate=Decimal("0.00"),
                amount_net=amount,
                amount_gross=amount,
            )

        response = self._get("payments:payment_list_api", o="-invoice_total")
        ids_by_invoice_total = [row["payment_id"] for row in self._rows(response)]
        self.assertLess(
            ids_by_invoice_total.index(payment_b.id),
            ids_by_invoice_total.index(payment_a.id),
        )

        response = self._get("payments:payment_list_api", o="invoice_number")
        ids_by_number = [row["payment_id"] for row in self._rows(response)]
        self.assertLess(
            ids_by_number.index(payment_a.id), ids_by_number.index(payment_b.id)
        )
