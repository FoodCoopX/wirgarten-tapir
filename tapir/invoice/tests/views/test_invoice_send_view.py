"""The admin action "per E-Mail senden"."""

import datetime
from unittest.mock import patch

from django.urls import reverse
from tapir.mail.triggers.transactional_trigger import TransactionalTrigger

from tapir.invoice.config import INVOICE_MAIL_RETRY_WINDOW_DAYS
from tapir.invoice.services.invoice_mail_sender import InvoiceMailSender
from tapir.invoice.tests.factories import InvoiceFactory
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_today


class TestInvoiceSendView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)
        self.invoice = InvoiceFactory.create()

    @patch.object(InvoiceMailSender, "send_invoice_mail", autospec=True)
    def test_post_asAdmin_sendsTheInvoiceMail(self, mock_send_invoice_mail):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_send", args=[self.invoice.id])
        )

        self.assertStatusCode(response, 200)
        mock_send_invoice_mail.assert_called_once()

    @patch.object(InvoiceMailSender, "send_invoice_mail", autospec=True)
    def test_post_asMember_returns403AndDoesNotSend(self, mock_send_invoice_mail):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.post(
            reverse("invoice:invoice_send", args=[self.invoice.id])
        )

        self.assertStatusCode(response, 403)
        mock_send_invoice_mail.assert_not_called()

    def test_post_featureFlagOff_returns404(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_send", args=[self.invoice.id])
        )

        self.assertStatusCode(response, 404)

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_outsideRetryWindow_returns400AndDoesNotSend(self, mock_fire_action):
        past_date = get_today(cache={}) - datetime.timedelta(
            days=INVOICE_MAIL_RETRY_WINDOW_DAYS + 1
        )
        self.invoice.invoice_date = past_date
        self.invoice.save(update_fields=["invoice_date"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_send", args=[self.invoice.id])
        )

        self.assertStatusCode(response, 400)
        mock_fire_action.assert_not_called()
        self.invoice.refresh_from_db()
        self.assertIsNone(self.invoice.sent_at)

    @patch.object(InvoiceMailSender, "send_invoice_mail", autospec=True)
    def test_post_insideRetryWindow_isSent(self, mock_send_invoice_mail):
        inside_window = get_today(cache={}) - datetime.timedelta(
            days=INVOICE_MAIL_RETRY_WINDOW_DAYS
        )
        self.invoice.invoice_date = inside_window
        self.invoice.save(update_fields=["invoice_date"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("invoice:invoice_send", args=[self.invoice.id])
        )

        self.assertStatusCode(response, 200)
        mock_send_invoice_mail.assert_called_once()
