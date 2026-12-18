"""The cron entry points: they do nothing while the feature is off and do not send twice."""

import datetime
from unittest.mock import ANY, call, patch

from django.test import override_settings

from tapir.mail.triggers.transactional_trigger import TransactionalTrigger

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.services.invoice_builder import InvoiceBatchResult, InvoiceBuilder
from tapir.invoice.services.invoice_mail_sender import InvoiceMailSender
from tapir.invoice.services.invoice_pdf_renderer import InvoicePdfRenderer
from tapir.invoice.tasks import (
    generate_invoices_for_today,
    send_invoice_mails_for_today,
)
from tapir.invoice.tests.factories import InvoiceFactory
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

# The schedule gate compares against this local time; noon is after the default 07:00.
NOON = datetime.datetime(year=2026, month=1, day=1, hour=12)


class TestInvoiceTasks(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)

    def test_generateInvoicesForToday_featureFlagOff_doesNotBuildInvoices(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

        with patch.object(InvoiceBuilder, "build_invoices_for_period") as build:
            with patch.object(InvoicePdfRenderer, "render_invoice") as render_invoice:
                created_invoice_ids = generate_invoices_for_today(
                    reference_date=datetime.date(2026, 1, 1)
                )

        self.assertEqual([], created_invoice_ids)
        build.assert_not_called()
        render_invoice.assert_not_called()

    def test_sendInvoiceMailsForToday_featureFlagOff_doesNothing(self):
        InvoiceFactory.create()
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

        with patch.object(TransactionalTrigger, "fire_action") as fire_action:
            sent_invoice_ids = send_invoice_mails_for_today(
                reference_date=datetime.date(2026, 1, 1), now=NOON
            )

        self.assertEqual([], sent_invoice_ids)
        fire_action.assert_not_called()

    def test_sendInvoiceMailsForToday_sendsTheUnsentInvoicesAndMarksThemSent(self):
        invoice = InvoiceFactory.create()

        with patch.object(TransactionalTrigger, "fire_action") as fire_action:
            sent_invoice_ids = send_invoice_mails_for_today(
                reference_date=datetime.date(2026, 1, 1), now=NOON
            )

        self.assertEqual([invoice.id], sent_invoice_ids)
        self.assertEqual(1, fire_action.call_count)
        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_SENT, invoice.status)

    def test_sendInvoiceMailsForToday_secondRun_sendsNothingAgain(self):
        InvoiceFactory.create()

        with patch.object(TransactionalTrigger, "fire_action"):
            send_invoice_mails_for_today(
                reference_date=datetime.date(2026, 1, 1), now=NOON
            )

        with patch.object(TransactionalTrigger, "fire_action") as fire_action:
            sent_invoice_ids = send_invoice_mails_for_today(
                reference_date=datetime.date(2026, 1, 1), now=NOON
            )

        self.assertEqual([], sent_invoice_ids)
        fire_action.assert_not_called()

    def test_sendInvoiceMailsForToday_insideRetryWindow_sendsIt(self):
        invoice = InvoiceFactory.create(invoice_date=datetime.date(2025, 12, 28))

        with patch.object(TransactionalTrigger, "fire_action") as fire_action:
            sent_invoice_ids = send_invoice_mails_for_today(
                reference_date=datetime.date(2026, 1, 1), now=NOON
            )

        self.assertEqual([invoice.id], sent_invoice_ids)
        fire_action.assert_called_once()

    def test_sendInvoiceMailsForToday_sendingDisabled_doesNotSend(self):
        InvoiceFactory.create()
        self._set_parameter(ParameterKeys.INVOICE_MAIL_SEND_ENABLED, False)

        with patch.object(TransactionalTrigger, "fire_action") as fire_action:
            sent_invoice_ids = send_invoice_mails_for_today(
                reference_date=datetime.date(2026, 1, 1), now=NOON
            )

        self.assertEqual([], sent_invoice_ids)
        fire_action.assert_not_called()

    def test_sendInvoiceMailsForToday_beforeConfiguredTime_doesNotSend(self):
        InvoiceFactory.create()
        self._set_parameter(ParameterKeys.INVOICE_MAIL_SEND_TIME, "18:00")

        with patch.object(TransactionalTrigger, "fire_action") as fire_action:
            sent_invoice_ids = send_invoice_mails_for_today(
                reference_date=datetime.date(2026, 1, 1),
                now=datetime.datetime(year=2026, month=1, day=1, hour=17, minute=59),
            )

        self.assertEqual([], sent_invoice_ids)
        fire_action.assert_not_called()

    def test_sendInvoiceMailsForToday_beforeConfiguredDay_doesNotSend(self):
        InvoiceFactory.create()
        self._set_parameter(ParameterKeys.INVOICE_MAIL_SEND_DAY, 5)

        with patch.object(TransactionalTrigger, "fire_action") as fire_action:
            sent_invoice_ids = send_invoice_mails_for_today(
                reference_date=datetime.date(2026, 1, 5),
                now=datetime.datetime(year=2026, month=1, day=5, hour=12),
            )

        self.assertEqual([], sent_invoice_ids)
        fire_action.assert_not_called()

    def test_sendInvoiceMailsForToday_fromConfiguredDayOnwards_sends(self):
        invoice = InvoiceFactory.create()
        self._set_parameter(ParameterKeys.INVOICE_MAIL_SEND_DAY, 5)

        with patch.object(TransactionalTrigger, "fire_action") as fire_action:
            sent_invoice_ids = send_invoice_mails_for_today(
                reference_date=datetime.date(2026, 1, 6), now=NOON
            )

        self.assertEqual([invoice.id], sent_invoice_ids)
        fire_action.assert_called_once()

    def test_sendInvoiceMailsForToday_outsideRetryWindow_doesNotSend(self):
        invoice = InvoiceFactory.create(invoice_date=datetime.date(2025, 12, 20))

        with patch.object(TransactionalTrigger, "fire_action") as fire_action:
            sent_invoice_ids = send_invoice_mails_for_today(
                reference_date=datetime.date(2026, 1, 1), now=NOON
            )

        self.assertEqual([], sent_invoice_ids)
        fire_action.assert_not_called()
        invoice.refresh_from_db()
        self.assertIsNone(invoice.sent_at)

    def test_generateInvoicesForToday_firstOfMonth_buildsThePreviousDayAndToday(self):
        with patch.object(InvoiceBuilder, "build_invoices_for_period") as build:
            build.return_value.created_invoices = []
            created_invoice_ids = generate_invoices_for_today(
                reference_date=datetime.date(2026, 2, 1)
            )

        self.assertEqual([], created_invoice_ids)
        self.assertEqual(
            [
                call(
                    period_start=datetime.date(2026, 1, 31),
                    period_end=datetime.date(2026, 1, 31),
                    cache=ANY,
                ),
                call(
                    period_start=datetime.date(2026, 2, 1),
                    period_end=datetime.date(2026, 2, 1),
                    cache=ANY,
                ),
            ],
            build.call_args_list,
        )

    @override_settings(INVOICE_RENDER_PDF_ON_CREATION=True)
    def test_generateInvoicesForToday_rendersEveryCreatedInvoice(self):
        invoice_a = InvoiceFactory.create(number="RE-20260001")
        invoice_b = InvoiceFactory.create(number="RE-20260002")

        with patch.object(InvoiceBuilder, "build_invoices_for_period") as build:
            with patch.object(InvoicePdfRenderer, "render_invoice") as render_invoice:
                build.return_value = InvoiceBatchResult(
                    created_invoices=[invoice_a, invoice_b]
                )
                created_invoice_ids = generate_invoices_for_today(
                    reference_date=datetime.date(2026, 1, 2)
                )

        self.assertEqual([invoice_a.id, invoice_b.id], created_invoice_ids)
        self.assertEqual(
            [
                call(invoice=invoice_a, cache=ANY),
                call(invoice=invoice_b, cache=ANY),
            ],
            render_invoice.call_args_list,
        )

    @override_settings(INVOICE_RENDER_PDF_ON_CREATION=True)
    def test_generateInvoicesForToday_renderFailureDoesNotStopTheOtherInvoices(self):
        invoice_a = InvoiceFactory.create(number="RE-20260001")
        invoice_b = InvoiceFactory.create(number="RE-20260002")

        with patch.object(InvoiceBuilder, "build_invoices_for_period") as build:
            with patch.object(
                InvoicePdfRenderer,
                "render_invoice",
                side_effect=[RuntimeError("boom"), None],
            ) as render_invoice:
                with self.assertLogs("tapir.invoice.tasks", level="ERROR") as logs:
                    build.return_value = InvoiceBatchResult(
                        created_invoices=[invoice_a, invoice_b]
                    )
                    created_invoice_ids = generate_invoices_for_today(
                        reference_date=datetime.date(2026, 1, 2)
                    )

        self.assertEqual([invoice_a.id, invoice_b.id], created_invoice_ids)
        self.assertEqual(2, render_invoice.call_count)
        self.assertIn("Could not render the PDF of invoice", logs.output[0])

    def test_generateInvoicesForToday_renderSettingOffDoesNotRender(self):
        invoice = InvoiceFactory.create()

        with patch.object(InvoiceBuilder, "build_invoices_for_period") as build:
            with patch.object(InvoicePdfRenderer, "render_invoice") as render_invoice:
                build.return_value = InvoiceBatchResult(created_invoices=[invoice])
                created_invoice_ids = generate_invoices_for_today(
                    reference_date=datetime.date(2026, 1, 2)
                )

        self.assertEqual([invoice.id], created_invoice_ids)
        render_invoice.assert_not_called()

    @override_settings(INVOICE_RENDER_PDF_ON_CREATION=True)
    def test_generateInvoicesForToday_firstOfMonthRendersBothBatches(self):
        invoice_a = InvoiceFactory.create(number="RE-20260001")
        invoice_b = InvoiceFactory.create(number="RE-20260002")

        with patch.object(InvoiceBuilder, "build_invoices_for_period") as build:
            with patch.object(InvoicePdfRenderer, "render_invoice") as render_invoice:
                build.side_effect = [
                    InvoiceBatchResult(created_invoices=[invoice_a]),
                    InvoiceBatchResult(created_invoices=[invoice_b]),
                ]
                created_invoice_ids = generate_invoices_for_today(
                    reference_date=datetime.date(2026, 2, 1)
                )

        self.assertEqual([invoice_a.id, invoice_b.id], created_invoice_ids)
        self.assertEqual(
            [
                call(invoice=invoice_a, cache=ANY),
                call(invoice=invoice_b, cache=ANY),
            ],
            render_invoice.call_args_list,
        )

    def test_sendInvoiceMail_creditNoteOutsideWindow_returnsFalse(self):
        credit_note = InvoiceFactory.create(
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            invoice_date=datetime.date(2025, 12, 1),
            period_start=datetime.date(2025, 12, 1),
            period_end=datetime.date(2025, 12, 20),
        )

        with patch.object(TransactionalTrigger, "fire_action") as fire_action:
            sent = InvoiceMailSender.send_invoice_mail(
                invoice=credit_note,
                cache={},
                reference_date=datetime.date(2026, 1, 1),
            )

        self.assertFalse(sent)
        fire_action.assert_not_called()
        credit_note.refresh_from_db()
        self.assertIsNone(credit_note.sent_at)
