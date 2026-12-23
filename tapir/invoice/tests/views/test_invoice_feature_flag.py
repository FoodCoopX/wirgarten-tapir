from django.test import override_settings
from django.urls import reverse

from tapir.invoice.config import INVOICE_PURPOSE_PRODUCT_CONTRACTS
from tapir.invoice.services.invoice_download_token_service import build_download_token
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceFeatureFlag(InvoiceViewsTestBase):
    def setUp(self):
        super().setUp()
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)
        self.member = MemberFactory.create(is_superuser=True)
        self.client.force_login(self.member)
        self.invoice = self.build_invoice(member=self.member)

    def test_everyInvoiceEndpoint_featureFlagOff_returns404(self):
        urls = [
            reverse("invoice:invoice_list"),
            reverse("invoice:invoice_admin_list"),
            reverse("invoice:invoice_download", args=[self.invoice.id]),
            reverse("invoice:invoice_preview", args=[self.invoice.id]),
            reverse(
                "invoice:invoice_potential_preview",
                args=[self.member.id, INVOICE_PURPOSE_PRODUCT_CONTRACTS, "2026-02-01"],
            ),
            reverse("invoice:invoice_export_csv"),
            reverse("invoice:invoice_month_zip"),
            reverse("invoice:invoice_api_list"),
            reverse("invoice:invoice_reconciliation"),
            reverse("invoice:invoice_send", args=[self.invoice.id]),
            reverse(
                "invoice:invoice_token_download",
                args=[build_download_token(self.invoice)],
            ),
        ]

        for url in urls:
            with self.subTest(url=url):
                self.assertStatusCode(self.client.get(url), 404)

    @override_settings(INVOICE_MODULE_ENABLED=False)
    def test_everyInvoiceEndpoint_moduleDisabled_returns404EvenIfParameterIsOn(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)
        urls = [
            reverse("invoice:invoice_admin_list"),
            reverse("invoice:invoice_download", args=[self.invoice.id]),
            reverse("invoice:invoice_preview", args=[self.invoice.id]),
            reverse("invoice:invoice_export_csv"),
            reverse("invoice:invoice_month_zip"),
        ]

        for url in urls:
            with self.subTest(url=url):
                self.assertStatusCode(self.client.get(url), 404)

    def test_cancel_featureFlagOff_returns404(self):
        response = self.client.post(
            reverse("invoice:invoice_cancel", args=[self.invoice.id])
        )

        self.assertStatusCode(response, 404)

    def test_reissue_featureFlagOff_returns404(self):
        response = self.client.post(
            reverse("invoice:invoice_reissue", args=[self.invoice.id])
        )

        self.assertStatusCode(response, 404)
