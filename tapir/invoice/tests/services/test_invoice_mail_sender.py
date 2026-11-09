"""The invoice mail: the trigger, the absolute download link and the "sent" marker."""

import datetime
from unittest.mock import patch

from django.utils import timezone
from tapir.mail.triggers.transactional_trigger import TransactionalTrigger

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_MAIL_RETRY_WINDOW_DAYS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.services.invoice_download_token_service import parse_download_token
from tapir.invoice.services.invoice_mail_sender import InvoiceMailSender
from tapir.invoice.tests.factories import InvoiceFactory
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_today


class TestInvoiceMailSender(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def _create_cancellation_credit_note(
        self,
        invoice_date: datetime.date,
        period_end: datetime.date,
        number: str,
    ):
        cancelled_invoice = InvoiceFactory.create(
            period_start=period_end - datetime.timedelta(days=30),
            period_end=period_end,
            invoice_date=period_end,
            status=INVOICE_STATUS_CANCELLED,
        )
        return InvoiceFactory.create(
            member=cancelled_invoice.member,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=cancelled_invoice,
            invoice_date=invoice_date,
            period_start=cancelled_invoice.period_start,
            period_end=cancelled_invoice.period_end,
            number=number,
        )

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_firesTheInvoiceTriggerWithTheInvoiceTokens(
        self, mock_fire_action
    ):
        invoice = InvoiceFactory.create(invoice_date=get_today(cache={}))

        InvoiceMailSender.send_invoice_mail(invoice=invoice, cache={})

        mock_fire_action.assert_called_once()
        trigger_data = mock_fire_action.call_args.args[0]
        self.assertEqual(Events.INVOICE_CREATED, trigger_data.key)
        self.assertEqual(invoice.member_id, trigger_data.recipient_id_in_base_queryset)
        self.assertEqual("RE-20260001", trigger_data.token_data["invoice_number"])
        self.assertIn("01.01.2026", trigger_data.token_data["period"])

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_downloadLinkIsAbsoluteAndRoundTrips(
        self, mock_fire_action
    ):
        invoice = InvoiceFactory.create(invoice_date=get_today(cache={}))

        InvoiceMailSender.send_invoice_mail(invoice=invoice, cache={})

        download_link = mock_fire_action.call_args.args[0].token_data["download_link"]
        self.assertTrue(download_link.startswith("http"))
        self.assertIn("/invoices/t/", download_link)
        self.assertEqual(
            invoice, parse_download_token(token=download_link.rsplit("/", 1)[-1])
        )

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_marksTheInvoiceAsSent(self, mock_fire_action):
        invoice = InvoiceFactory.create(invoice_date=get_today(cache={}))

        InvoiceMailSender.send_invoice_mail(invoice=invoice, cache={})

        invoice.refresh_from_db()
        self.assertIsNotNone(invoice.sent_at)
        self.assertEqual(INVOICE_STATUS_SENT, invoice.status)

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_alreadySent_returnsFalse(self, mock_fire_action):
        invoice = InvoiceFactory.create(
            invoice_date=get_today(cache={}),
            status=INVOICE_STATUS_SENT,
        )
        invoice.sent_at = timezone.now()
        invoice.save(update_fields=["sent_at"])

        sent = InvoiceMailSender.send_invoice_mail(invoice=invoice, cache={})

        self.assertFalse(sent)
        mock_fire_action.assert_not_called()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_outsideRetryWindow_returnsFalse(self, mock_fire_action):
        past_date = get_today(cache={}) - datetime.timedelta(
            days=INVOICE_MAIL_RETRY_WINDOW_DAYS + 1
        )
        invoice = InvoiceFactory.create(invoice_date=past_date)

        sent = InvoiceMailSender.send_invoice_mail(invoice=invoice, cache={})

        self.assertFalse(sent)
        mock_fire_action.assert_not_called()
        invoice.refresh_from_db()
        self.assertIsNone(invoice.sent_at)

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_insideRetryWindow_sendsIt(self, mock_fire_action):
        inside_window = get_today(cache={}) - datetime.timedelta(
            days=INVOICE_MAIL_RETRY_WINDOW_DAYS
        )
        invoice = InvoiceFactory.create(invoice_date=inside_window)

        sent = InvoiceMailSender.send_invoice_mail(invoice=invoice, cache={})

        self.assertTrue(sent)
        mock_fire_action.assert_called_once()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendUnsentInvoicesUntil_onlySendsUnsentInvoicesUpToTheReferenceDate(
        self, mock_fire_action
    ):
        reference_date = datetime.date(2026, 2, 1)
        unsent_invoice = InvoiceFactory.create(
            period_start=datetime.date(2026, 1, 1),
            invoice_date=reference_date,
        )
        InvoiceFactory.create(
            period_start=datetime.date(2026, 3, 1),
            invoice_date=reference_date,
            number="RE-20260003",
        )
        already_sent = InvoiceFactory.create(
            period_start=datetime.date(2026, 1, 1),
            invoice_date=reference_date,
            number="RE-20260004",
            status=INVOICE_STATUS_SENT,
        )
        already_sent.sent_at = timezone.now()
        already_sent.save(update_fields=["sent_at"])

        sent_invoice_ids = InvoiceMailSender.send_unsent_invoices_until(
            reference_date=reference_date, cache={}
        )

        self.assertEqual([unsent_invoice.id], sent_invoice_ids)
        self.assertEqual(1, mock_fire_action.call_count)

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_creditNoteWithRecentPeriodEnd_sendsItEvenWithAnOldInvoiceDate(
        self, mock_fire_action
    ):
        reference_date = datetime.date(2026, 1, 1)
        credit_note = InvoiceFactory.create(
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            invoice_date=datetime.date(2025, 12, 1),
            period_start=datetime.date(2025, 12, 1),
            period_end=datetime.date(2025, 12, 31),
            number="GU-20250001",
        )

        sent = InvoiceMailSender.send_invoice_mail(
            invoice=credit_note, cache={}, reference_date=reference_date
        )

        self.assertTrue(sent)
        mock_fire_action.assert_called_once()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_creditNoteWithOldPeriodEnd_returnsFalse(
        self, mock_fire_action
    ):
        reference_date = datetime.date(2026, 1, 1)
        credit_note = InvoiceFactory.create(
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            invoice_date=datetime.date(2025, 12, 1),
            period_start=datetime.date(2025, 12, 1),
            period_end=datetime.date(2025, 12, 20),
            number="GU-20250002",
        )

        sent = InvoiceMailSender.send_invoice_mail(
            invoice=credit_note, cache={}, reference_date=reference_date
        )

        self.assertFalse(sent)
        mock_fire_action.assert_not_called()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendUnsentInvoicesUntil_creditNoteWithRecentPeriodEnd_isSent(
        self, mock_fire_action
    ):
        reference_date = datetime.date(2026, 1, 1)
        credit_note = InvoiceFactory.create(
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            invoice_date=datetime.date(2025, 12, 1),
            period_start=datetime.date(2025, 12, 1),
            period_end=datetime.date(2025, 12, 31),
            number="GU-20250003",
        )

        sent_invoice_ids = InvoiceMailSender.send_unsent_invoices_until(
            reference_date=reference_date, cache={}
        )

        self.assertEqual([credit_note.id], sent_invoice_ids)
        mock_fire_action.assert_called_once()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendUnsentInvoicesUntil_creditNoteWithOldPeriodEnd_isSkipped(
        self, mock_fire_action
    ):
        reference_date = datetime.date(2026, 1, 1)
        InvoiceFactory.create(
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            invoice_date=datetime.date(2025, 12, 1),
            period_start=datetime.date(2025, 12, 1),
            period_end=datetime.date(2025, 12, 20),
            number="GU-20250004",
        )

        sent_invoice_ids = InvoiceMailSender.send_unsent_invoices_until(
            reference_date=reference_date, cache={}
        )

        self.assertEqual([], sent_invoice_ids)
        mock_fire_action.assert_not_called()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendUnsentInvoicesUntil_outsideRetryWindow_skipsIt(self, mock_fire_action):
        past_date = datetime.date(2026, 2, 1) - datetime.timedelta(
            days=INVOICE_MAIL_RETRY_WINDOW_DAYS + 1
        )
        InvoiceFactory.create(
            period_start=datetime.date(2026, 1, 1),
            invoice_date=past_date,
        )

        sent_invoice_ids = InvoiceMailSender.send_unsent_invoices_until(
            reference_date=datetime.date(2026, 2, 1), cache={}
        )

        self.assertEqual([], sent_invoice_ids)
        mock_fire_action.assert_not_called()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendUnsentInvoicesUntil_insideRetryWindow_isSent(self, mock_fire_action):
        inside_window = datetime.date(2026, 2, 1) - datetime.timedelta(
            days=INVOICE_MAIL_RETRY_WINDOW_DAYS
        )
        invoice = InvoiceFactory.create(
            period_start=datetime.date(2026, 1, 1),
            invoice_date=inside_window,
        )

        sent_invoice_ids = InvoiceMailSender.send_unsent_invoices_until(
            reference_date=datetime.date(2026, 2, 1), cache={}
        )

        self.assertEqual([invoice.id], sent_invoice_ids)
        mock_fire_action.assert_called_once()

    def test_getMailRelevantDate_creditNote_returnsPeriodEnd(self):
        credit_note = InvoiceFactory.create(
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            invoice_date=datetime.date(2025, 12, 1),
            period_start=datetime.date(2025, 12, 1),
            period_end=datetime.date(2025, 12, 31),
            number="GU-20250005",
        )

        self.assertEqual(
            datetime.date(2025, 12, 31),
            InvoiceMailSender.get_mail_relevant_date(invoice=credit_note),
        )

    def test_getMailRelevantDate_cancellationCreditNote_returnsInvoiceDate(self):
        credit_note = self._create_cancellation_credit_note(
            invoice_date=datetime.date(2026, 1, 10),
            period_end=datetime.date(2025, 12, 31),
            number="GU-20250006",
        )

        self.assertEqual(
            datetime.date(2026, 1, 10),
            InvoiceMailSender.get_mail_relevant_date(invoice=credit_note),
        )

    def test_isMailable_cancelled_returnsFalse(self):
        invoice = InvoiceFactory.create(
            invoice_date=get_today(cache={}),
            status=INVOICE_STATUS_CANCELLED,
        )

        self.assertFalse(
            InvoiceMailSender.is_mailable(
                invoice=invoice, cache={}, reference_date=get_today(cache={})
            )
        )

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_cancelled_returnsFalse(self, mock_fire_action):
        invoice = InvoiceFactory.create(
            invoice_date=get_today(cache={}),
            status=INVOICE_STATUS_CANCELLED,
        )

        sent = InvoiceMailSender.send_invoice_mail(invoice=invoice, cache={})

        self.assertFalse(sent)
        mock_fire_action.assert_not_called()
        invoice.refresh_from_db()
        self.assertIsNone(invoice.sent_at)

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendUnsentInvoicesUntil_cancelled_isSkipped(self, mock_fire_action):
        reference_date = datetime.date(2026, 2, 1)
        InvoiceFactory.create(
            period_start=datetime.date(2026, 1, 1),
            invoice_date=reference_date,
            status=INVOICE_STATUS_CANCELLED,
        )

        sent_invoice_ids = InvoiceMailSender.send_unsent_invoices_until(
            reference_date=reference_date, cache={}
        )

        self.assertEqual([], sent_invoice_ids)
        mock_fire_action.assert_not_called()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_cancellationCreditNoteWithTodaysInvoiceDate_sendsIt(
        self, mock_fire_action
    ):
        today = get_today(cache={})
        credit_note = self._create_cancellation_credit_note(
            invoice_date=today,
            period_end=today - datetime.timedelta(days=60),
            number="GU-20250007",
        )

        sent = InvoiceMailSender.send_invoice_mail(invoice=credit_note, cache={})

        self.assertTrue(sent)
        mock_fire_action.assert_called_once()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendInvoiceMail_cancellationCreditNoteWithOldInvoiceDate_returnsFalse(
        self, mock_fire_action
    ):
        credit_note = self._create_cancellation_credit_note(
            invoice_date=datetime.date(2026, 1, 1),
            period_end=datetime.date(2026, 1, 31),
            number="GU-20250008",
        )

        sent = InvoiceMailSender.send_invoice_mail(
            invoice=credit_note,
            cache={},
            reference_date=datetime.date(2026, 2, 1),
        )

        self.assertFalse(sent)
        mock_fire_action.assert_not_called()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendUnsentInvoicesUntil_cancellationCreditNoteWithOldPeriodEnd_isSkipped(
        self, mock_fire_action
    ):
        self._create_cancellation_credit_note(
            invoice_date=datetime.date(2026, 1, 30),
            period_end=datetime.date(2025, 12, 31),
            number="GU-20250009",
        )

        sent_invoice_ids = InvoiceMailSender.send_unsent_invoices_until(
            reference_date=datetime.date(2026, 2, 1), cache={}
        )

        self.assertEqual([], sent_invoice_ids)
        mock_fire_action.assert_not_called()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_sendUnsentInvoicesUntil_cancellationCreditNoteWithRecentPeriodEnd_isSkipped(
        self, mock_fire_action
    ):
        self._create_cancellation_credit_note(
            invoice_date=datetime.date(2026, 1, 1),
            period_end=datetime.date(2026, 1, 31),
            number="GU-20250010",
        )

        sent_invoice_ids = InvoiceMailSender.send_unsent_invoices_until(
            reference_date=datetime.date(2026, 2, 1), cache={}
        )

        self.assertEqual([], sent_invoice_ids)
        mock_fire_action.assert_not_called()
