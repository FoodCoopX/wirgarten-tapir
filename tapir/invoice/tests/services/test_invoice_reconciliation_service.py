"""The reconciliation table: invoiced, debited and paid out amounts per member."""

import datetime
from decimal import Decimal

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_CANCELLED,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_reconciliation_service import (
    InvoiceReconciliationService,
)
from tapir.payments.config import (
    PAYMENT_TYPE_COOP_SHARES,
    PAYMENT_TYPE_CREDIT_PAYOUT,
)
from tapir.payments.tests.factories import MemberCreditFactory
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    PaymentFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoiceReconciliationService(TapirIntegrationTest):
    @staticmethod
    def build_invoice(
        member,
        number,
        document_type,
        amount_gross,
        purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
        period_start=datetime.date(year=2026, month=1, day=1),
        status=None,
        references_invoice=None,
    ) -> Invoice:
        values = {
            "member": member,
            "purpose": purpose,
            "document_type": document_type,
            "period_start": period_start,
            "period_end": period_start.replace(day=28),
            "invoice_date": period_start,
            "number": number,
            "references_invoice": references_invoice,
        }
        if status is not None:
            values["status"] = status
        invoice = Invoice.objects.create(**values)
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name="Ernteanteil",
            quantity=Decimal("1.00"),
            unit_price_net=amount_gross,
            tax_rate=Decimal("0.00"),
            amount_net=amount_gross,
            amount_gross=amount_gross,
        )
        return invoice

    def test_buildRows_cancelledInvoiceAndCancellationCreditNote_areVoid(self):
        member = MemberFactory.create()
        invoice = self.build_invoice(
            member=member,
            number="RE-CANCELLED",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
            status=INVOICE_STATUS_CANCELLED,
        )
        self.build_invoice(
            member=member,
            number="GU-CANCELLED",
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            amount_gross=Decimal("-100.00"),
            purpose=INVOICE_PURPOSE_CREDITS,
            references_invoice=invoice,
        )
        PaymentFactory.create(mandate_ref__member=member, amount=Decimal("100.00"))
        PaymentFactory.create(
            mandate_ref__member=member,
            amount=Decimal("-100.00"),
            type=PAYMENT_TYPE_CREDIT_PAYOUT,
        )

        rows = InvoiceReconciliationService.build_rows(cache={})

        row = rows[0]
        self.assertEqual(Decimal("0.00"), row["invoices_total"])
        self.assertEqual(Decimal("0.00"), row["credit_notes_total"])
        self.assertEqual(Decimal("100.00"), row["debits_total"])
        self.assertEqual(Decimal("100.00"), row["payouts_total"])
        self.assertEqual(Decimal("0.00"), row["difference"])
        self.assertFalse(row["is_mismatch"])

    def test_buildRows_cancelledInvoiceWithoutCorrection_isAMismatch(self):
        member = MemberFactory.create()
        self.build_invoice(
            member=member,
            number="RE-CANCELLED",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
            status=INVOICE_STATUS_CANCELLED,
        )
        PaymentFactory.create(mandate_ref__member=member, amount=Decimal("100.00"))

        rows = InvoiceReconciliationService.build_rows(cache={})

        row = rows[0]
        self.assertEqual(Decimal("0.00"), row["invoices_total"])
        self.assertEqual(Decimal("100.00"), row["debits_total"])
        self.assertEqual(Decimal("-100.00"), row["difference"])
        self.assertTrue(row["is_mismatch"])

    def test_buildRows_reissuedInvoice_isNotAMismatch(self):
        member = MemberFactory.create()
        old_invoice = self.build_invoice(
            member=member,
            number="RE-OLD",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
            status=INVOICE_STATUS_CANCELLED,
        )
        self.build_invoice(
            member=member,
            number="GU-OLD",
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            amount_gross=Decimal("-100.00"),
            purpose=INVOICE_PURPOSE_CREDITS,
            references_invoice=old_invoice,
        )
        self.build_invoice(
            member=member,
            number="RE-NEW",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
        )
        PaymentFactory.create(mandate_ref__member=member, amount=Decimal("100.00"))

        rows = InvoiceReconciliationService.build_rows(cache={})

        row = rows[0]
        self.assertEqual(Decimal("100.00"), row["invoices_total"])
        self.assertEqual(Decimal("0.00"), row["credit_notes_total"])
        self.assertEqual(Decimal("100.00"), row["debits_total"])
        self.assertEqual(Decimal("0.00"), row["difference"])
        self.assertFalse(row["is_mismatch"])

    def test_buildRows_invoiceCreditNoteDebitAndPayoutAddUp_isNotAMismatch(self):
        member = MemberFactory.create()
        self.build_invoice(
            member=member,
            number="RE-1",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
        )
        self.build_invoice(
            member=member,
            number="GU-1",
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            amount_gross=Decimal("-30.00"),
            purpose=INVOICE_PURPOSE_CREDITS,
        )
        PaymentFactory.create(mandate_ref__member=member, amount=Decimal("100.00"))
        PaymentFactory.create(
            mandate_ref__member=member,
            amount=Decimal("-30.00"),
            type=PAYMENT_TYPE_CREDIT_PAYOUT,
        )

        rows = InvoiceReconciliationService.build_rows(cache={})

        self.assertEqual(1, len(rows))
        row = rows[0]
        self.assertEqual(Decimal("100.00"), row["invoices_total"])
        self.assertEqual(Decimal("-30.00"), row["credit_notes_total"])
        self.assertEqual(Decimal("100.00"), row["debits_total"])
        self.assertEqual(Decimal("30.00"), row["payouts_total"])
        self.assertEqual(Decimal("0.00"), row["difference"])
        self.assertFalse(row["is_mismatch"])

    def test_buildRows_debitDiffersFromInvoice_isAMismatch(self):
        member = MemberFactory.create()
        self.build_invoice(
            member=member,
            number="RE-1",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
        )
        PaymentFactory.create(mandate_ref__member=member, amount=Decimal("50.00"))

        rows = InvoiceReconciliationService.build_rows(cache={})

        self.assertEqual(1, len(rows))
        self.assertEqual(Decimal("50.00"), rows[0]["difference"])
        self.assertTrue(rows[0]["is_mismatch"])

    def test_buildRows_twoDebitTypes_areSummed(self):
        member = MemberFactory.create()
        self.build_invoice(
            member=member,
            number="RE-1",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
        )
        PaymentFactory.create(mandate_ref__member=member, amount=Decimal("60.00"))
        PaymentFactory.create(
            mandate_ref__member=member,
            amount=Decimal("40.00"),
            type=PAYMENT_TYPE_COOP_SHARES,
        )

        rows = InvoiceReconciliationService.build_rows(cache={})

        self.assertEqual(Decimal("100.00"), rows[0]["debits_total"])
        self.assertEqual(Decimal("0.00"), rows[0]["difference"])
        self.assertFalse(rows[0]["is_mismatch"])

    def test_buildRows_creditNoteWithoutPayout_isAMismatch(self):
        member = MemberFactory.create()
        self.build_invoice(
            member=member,
            number="RE-1",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
        )
        self.build_invoice(
            member=member,
            number="GU-1",
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            amount_gross=Decimal("-30.00"),
            purpose=INVOICE_PURPOSE_CREDITS,
        )
        # The credit never got a payout: the invoice side documents it, the payment does not.
        PaymentFactory.create(mandate_ref__member=member, amount=Decimal("100.00"))
        MemberCreditFactory.create(member=member, amount=Decimal("30.00"))

        rows = InvoiceReconciliationService.build_rows(cache={})

        self.assertEqual(1, len(rows))
        self.assertEqual(Decimal("-30.00"), rows[0]["difference"])
        self.assertTrue(rows[0]["is_mismatch"])
        # The credit is still visible as information, even though it explains no payment.
        self.assertEqual(Decimal("30.00"), rows[0]["credits_total"])

    def test_buildRows_payoutWithoutCreditNote_isAMismatch(self):
        member = MemberFactory.create()
        self.build_invoice(
            member=member,
            number="RE-1",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
        )
        PaymentFactory.create(mandate_ref__member=member, amount=Decimal("100.00"))
        # A payout without its credit note: the payment side is 30 lower than the invoice side.
        PaymentFactory.create(
            mandate_ref__member=member,
            amount=Decimal("-30.00"),
            type=PAYMENT_TYPE_CREDIT_PAYOUT,
        )

        rows = InvoiceReconciliationService.build_rows(cache={})

        self.assertEqual(1, len(rows))
        self.assertEqual(Decimal("0.00"), rows[0]["credit_notes_total"])
        self.assertEqual(Decimal("30.00"), rows[0]["payouts_total"])
        self.assertEqual(Decimal("30.00"), rows[0]["difference"])
        self.assertTrue(rows[0]["is_mismatch"])

    def test_buildRows_onlyMismatches_skipsTheMatchingMembers(self):
        matching_member = MemberFactory.create()
        self.build_invoice(
            member=matching_member,
            number="RE-1",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
        )
        PaymentFactory.create(
            mandate_ref__member=matching_member, amount=Decimal("100.00")
        )

        mismatching_member = MemberFactory.create()
        self.build_invoice(
            member=mismatching_member,
            number="RE-2",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
        )
        PaymentFactory.create(
            mandate_ref__member=mismatching_member, amount=Decimal("10.00")
        )

        rows = InvoiceReconciliationService.build_rows(cache={}, only_mismatches=True)

        self.assertEqual(1, len(rows))
        self.assertEqual(mismatching_member.id, rows[0]["member"].id)

    def test_buildRows_periodFilter_ignoresMembersOfOtherPeriods(self):
        # PaymentFactory uses a fixed due date (2023-03-22), so the period has to contain it.
        matching_member = MemberFactory.create()
        self.build_invoice(
            member=matching_member,
            number="RE-1",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
            period_start=datetime.date(year=2023, month=3, day=1),
        )
        PaymentFactory.create(
            mandate_ref__member=matching_member, amount=Decimal("100.00")
        )

        other_member = MemberFactory.create()
        self.build_invoice(
            member=other_member,
            number="RE-2",
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            amount_gross=Decimal("100.00"),
            period_start=datetime.date(year=2026, month=1, day=1),
        )

        period_2023 = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2023, month=1, day=1),
            end_date=datetime.date(year=2023, month=12, day=31),
        )

        rows = InvoiceReconciliationService.build_rows(
            cache={}, growing_period=period_2023
        )

        self.assertEqual(1, len(rows))
        self.assertEqual(matching_member.id, rows[0]["member"].id)
        self.assertEqual(Decimal("0.00"), rows[0]["difference"])
