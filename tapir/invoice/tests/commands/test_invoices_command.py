"""The batch command: it must reach the same services as the API.

The assertions check the resulting database state and, where the command is about reporting, the
captured output - the same way the other command tests in this repository work.
"""

import datetime
import io
from decimal import Decimal
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.utils import timezone

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_builder import InvoiceBuilder, InvoiceBatchResult
from tapir.payments.models import MemberCredit
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

JANUARY_2026 = datetime.date(year=2026, month=1, day=1)


class TestInvoicesCommand(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)

    @patch.object(InvoiceBuilder, "build_invoices_for_period", autospec=True)
    def test_create_withReferenceDate_buildsThatPeriod(
        self, mock_build_invoices_for_period
    ):
        output = io.StringIO()
        mock_build_invoices_for_period.return_value = InvoiceBatchResult(
            created_invoices=[], errors=["member 1 has no data"]
        )

        call_command(
            "invoices",
            "create",
            "--reference-date",
            "2026-01-01",
            stdout=output,
        )

        mock_build_invoices_for_period.assert_called_once()
        self.assertEqual(
            JANUARY_2026,
            mock_build_invoices_for_period.call_args.kwargs["period_start"],
        )
        self.assertEqual(
            JANUARY_2026, mock_build_invoices_for_period.call_args.kwargs["period_end"]
        )
        self.assertIn("member 1 has no data", output.getvalue())

    @patch.object(InvoiceBuilder, "build_invoices_for_period", autospec=True)
    def test_create_featureFlagOff_warnsButStillBuilds(
        self, mock_build_invoices_for_period
    ):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)
        output = io.StringIO()
        mock_build_invoices_for_period.return_value = InvoiceBatchResult()

        call_command(
            "invoices", "create", "--reference-date", "2026-01-01", stdout=output
        )

        mock_build_invoices_for_period.assert_called_once()
        self.assertIn(ParameterKeys.INVOICE_ENABLED, output.getvalue())

    def test_list_printsTheInvoicesOfThatPeriod(self):
        self.build_invoice()
        self.build_invoice(
            number="RE-20260002", period_start=datetime.date(year=2026, month=3, day=1)
        )
        output = io.StringIO()

        call_command(
            "invoices", "list", "--reference-date", "2026-01-15", stdout=output
        )

        self.assertIn("RE-20260001", output.getvalue())
        self.assertNotIn("RE-20260002", output.getvalue())

    def test_delete_dryRun_changesNothing(self):
        invoice = self.build_invoice()
        output = io.StringIO()

        call_command(
            "invoices",
            "delete",
            "--reference-date",
            "2026-01-01",
            "--dry-run",
            stdout=output,
        )

        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())
        self.assertIn("Dry run", output.getvalue())

    def test_delete_noConfirm_deletesTheInvoicesOfThatPeriod(self):
        invoice = self.build_invoice()
        other_invoice = self.build_invoice(
            number="RE-20260002", period_start=datetime.date(year=2026, month=3, day=1)
        )
        output = io.StringIO()

        call_command(
            "invoices",
            "delete",
            "--reference-date",
            "2026-01-01",
            "--no-confirm",
            stdout=output,
        )

        self.assertFalse(Invoice.objects.filter(id=invoice.id).exists())
        self.assertTrue(Invoice.objects.filter(id=other_invoice.id).exists())
        self.assertIn("Deleted 1 invoices", output.getvalue())

    def test_delete_withReferencingCreditNote_raisesCommandErrorAndKeepsBoth(self):
        invoice = self.build_invoice()
        credit_note = Invoice.objects.create(
            member=invoice.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=invoice,
            period_start=JANUARY_2026,
            period_end=JANUARY_2026.replace(day=28),
            invoice_date=JANUARY_2026,
            number="GU-20260001",
            status=INVOICE_STATUS_CREATED,
        )

        with self.assertRaises(CommandError):
            call_command(
                "invoices",
                "delete",
                "--reference-date",
                "2026-01-01",
                "--no-confirm",
                stdout=io.StringIO(),
            )

        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())
        self.assertTrue(Invoice.objects.filter(id=credit_note.id).exists())

    def test_delete_sentInvoice_raisesCommandErrorAndKeepsTheInvoice(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT)

        with self.assertRaises(CommandError):
            call_command(
                "invoices",
                "delete",
                "--reference-date",
                "2026-01-01",
                "--no-confirm",
                stdout=io.StringIO(),
            )

        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())

    def test_delete_cancelledNotSentInvoice_deletesIt(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CANCELLED)

        call_command(
            "invoices",
            "delete",
            "--reference-date",
            "2026-01-01",
            "--no-confirm",
            stdout=io.StringIO(),
        )

        self.assertFalse(Invoice.objects.filter(id=invoice.id).exists())

    def test_delete_cancelledSentInvoice_raisesCommandErrorAndKeepsTheInvoice(self):
        invoice = self.build_invoice(
            status=INVOICE_STATUS_CANCELLED, sent_at=timezone.now()
        )

        with self.assertRaises(CommandError):
            call_command(
                "invoices",
                "delete",
                "--reference-date",
                "2026-01-01",
                "--no-confirm",
                stdout=io.StringIO(),
            )

        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())

    def test_cancel_default_cancelsTheInvoicesOfThatPeriod(self):
        invoice = self.build_invoice()
        other_invoice = self.build_invoice(
            number="RE-20260002",
            period_start=datetime.date(year=2026, month=3, day=1),
        )
        output = io.StringIO()

        call_command(
            "invoices", "cancel", "--reference-date", "2026-01-01", stdout=output
        )

        invoice.refresh_from_db()
        other_invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertFalse(invoice.credit_notes.exists())
        self.assertEqual(INVOICE_STATUS_CREATED, other_invoice.status)
        self.assertIn("Cancelled 1 invoices", output.getvalue())

    def test_cancel_withCreateCreditNote_createsTheCreditNote(self):
        invoice = self.build_invoice()
        output = io.StringIO()

        call_command(
            "invoices",
            "cancel",
            "--reference-date",
            "2026-01-01",
            "--create-credit-note",
            stdout=output,
        )

        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertEqual(1, invoice.credit_notes.count())
        credit_note = invoice.credit_notes.get()
        self.assertEqual(INVOICE_DOCUMENT_TYPE_CREDIT_NOTE, credit_note.document_type)
        self.assertEqual(INVOICE_PURPOSE_CREDITS, credit_note.purpose)
        # The cancellation credit note is mailed automatically, exactly like through the admin
        # action, so it is sent right away.
        self.assertEqual(INVOICE_STATUS_SENT, credit_note.status)
        self.assertIsNotNone(credit_note.sent_at)

    def test_cancel_dryRun_changesNothing(self):
        invoice = self.build_invoice()
        output = io.StringIO()

        call_command(
            "invoices",
            "cancel",
            "--reference-date",
            "2026-01-01",
            "--create-credit-note",
            "--dry-run",
            stdout=output,
        )

        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CREATED, invoice.status)
        self.assertFalse(invoice.credit_notes.exists())
        self.assertIn("Dry run", output.getvalue())

    def test_cancel_withExistingCreditNote_skipsTheInvoice(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT)
        credit_note = Invoice.objects.create(
            member=invoice.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=invoice,
            period_start=JANUARY_2026,
            period_end=JANUARY_2026.replace(day=28),
            invoice_date=JANUARY_2026,
            number="GU-20260001",
            status=INVOICE_STATUS_CREATED,
        )
        output = io.StringIO()

        call_command(
            "invoices",
            "cancel",
            "--reference-date",
            "2026-01-01",
            "--create-credit-note",
            stdout=output,
        )

        invoice.refresh_from_db()
        credit_note.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_SENT, invoice.status)
        self.assertEqual(INVOICE_STATUS_CREATED, credit_note.status)
        self.assertEqual(1, invoice.credit_notes.count())
        self.assertIn("Skipped 1", output.getvalue())

    def test_cancel_cancelledInvoice_skipsIt(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CANCELLED)
        output = io.StringIO()

        call_command(
            "invoices", "cancel", "--reference-date", "2026-01-01", stdout=output
        )

        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertIn("Cancelled 0 invoices", output.getvalue())
        self.assertIn("Skipped 1", output.getvalue())

    @patch("builtins.input")
    def test_delete_withoutConfirmation_aborts(self, mock_input):
        invoice = self.build_invoice()
        output = io.StringIO()
        mock_input.return_value = "n"

        call_command(
            "invoices", "delete", "--reference-date", "2026-01-01", stdout=output
        )

        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())
        self.assertIn("Aborting", output.getvalue())

    def test_unknownAction_raisesCommandError(self):
        with self.assertRaises(CommandError):
            call_command("invoices", "nonsense")

    def test_invalidReferenceDate_raisesCommandError(self):
        with self.assertRaises(CommandError):
            call_command("invoices", "list", "--reference-date", "01.01.2026")

    def build_invoice(
        self,
        period_start: datetime.date = JANUARY_2026,
        number: str = "RE-20260001",
        status: str = INVOICE_STATUS_CREATED,
        sent_at: datetime.datetime | None = None,
    ) -> Invoice:
        invoice = Invoice.objects.create(
            member=MemberFactory.create(),
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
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
        return invoice

    def _attach_payment(self, invoice, exported: bool):
        if exported:
            payment = PaymentFactory.create(
                mandate_ref__member=invoice.member, amount=Decimal("107.00")
            )
        else:
            payment = PaymentFactory.create(
                mandate_ref__member=invoice.member,
                amount=Decimal("107.00"),
                transaction=None,
                status=Payment.PaymentStatus.OPEN,
            )
        invoice.items.update(payment=payment)
        return payment

    def test_cancel_exportedPayment_createsPayout(self):
        invoice = self.build_invoice(number="RE-EXPORTED")
        payment = self._attach_payment(invoice, exported=True)
        output = io.StringIO()

        call_command(
            "invoices",
            "cancel",
            "--reference-date",
            "2026-01-01",
            "--create-credit-note",
            stdout=output,
        )

        self.assertEqual(1, MemberCredit.objects.count())
        credit = MemberCredit.objects.get()
        self.assertEqual(Decimal("-107.00"), credit.payout_payment.amount)
        self.assertTrue(Payment.objects.filter(id=payment.id).exists())

    def test_delete_exportedPayment_raisesCommandErrorAndKeepsBoth(self):
        invoice = self.build_invoice(number="RE-EXPORTED-DELETE")
        payment = self._attach_payment(invoice, exported=True)

        with self.assertRaises(CommandError):
            call_command(
                "invoices",
                "delete",
                "--reference-date",
                "2026-01-01",
                "--no-confirm",
                stdout=io.StringIO(),
            )

        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())
        self.assertTrue(Payment.objects.filter(id=payment.id).exists())

    def test_delete_unexportedPayment_deletesBoth(self):
        invoice = self.build_invoice(number="RE-UNEXPORTED-DELETE")
        payment = self._attach_payment(invoice, exported=False)

        call_command(
            "invoices",
            "delete",
            "--reference-date",
            "2026-01-01",
            "--no-confirm",
            stdout=io.StringIO(),
        )

        self.assertFalse(Invoice.objects.filter(id=invoice.id).exists())
        self.assertFalse(Payment.objects.filter(id=payment.id).exists())
