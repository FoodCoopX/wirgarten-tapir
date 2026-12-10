import datetime
from decimal import Decimal
from unittest.mock import patch

from django.urls import reverse

from tapir.invoice.config import INVOICE_PURPOSE_PRODUCT_CONTRACTS
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoicePotentialPreviewViewGet(InvoiceViewsTestBase):
    """The preview of an invoice that does not exist yet: inline, with the VORSCHAU mark."""

    def setUp(self):
        super().setUp()
        self.member = MemberFactory.create(is_superuser=False)
        self.preview_invoice = Invoice(
            member=self.member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=datetime.date(year=2026, month=2, day=1),
            period_end=datetime.date(year=2026, month=2, day=28),
            invoice_date=datetime.date(year=2026, month=1, day=15),
            due_date=datetime.date(year=2026, month=1, day=29),
        )
        self.preview_items = [
            InvoiceItem(
                product_name="Ernteanteile",
                period_text="01.02.2026 – 28.02.2026",
                kind="product",
                quantity=Decimal("1.00"),
                unit_price_net=Decimal("100.00"),
                tax_rate=Decimal("7.00"),
                amount_net=Decimal("100.00"),
                amount_gross=Decimal("107.00"),
            )
        ]

    def preview_url(self, member=None, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS):
        return reverse(
            "invoice:invoice_potential_preview",
            args=[(member or self.member).id, purpose, "2026-02-01"],
        )

    @patch.object(MemberInvoiceOverviewService, "build_preview_invoice", autospec=True)
    def test_get_ownPreview_returnsThePdfInline(self, mock_build_preview_invoice):
        self.client.force_login(self.member)
        mock_build_preview_invoice.return_value = (
            self.preview_invoice,
            self.preview_items,
        )

        response = self.client.get(self.preview_url())

        # Not assertStatusCode: the PDF body is binary and that helper decodes it as UTF-8.
        self.assertEqual(200, response.status_code)
        self.assertEqual("application/pdf", response["Content-Type"])
        self.assertIn("inline", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertEqual(
            (INVOICE_PURPOSE_PRODUCT_CONTRACTS, datetime.date(2026, 2, 1)),
            (
                mock_build_preview_invoice.call_args.kwargs["purpose"],
                mock_build_preview_invoice.call_args.kwargs["period_start"],
            ),
        )

    def test_get_foreignPreviewAsMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(self.preview_url())

        self.assertStatusCode(response, 403)

    @patch.object(MemberInvoiceOverviewService, "build_preview_invoice", autospec=True)
    def test_get_foreignPreviewAsAdmin_isAllowed(self, mock_build_preview_invoice):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        mock_build_preview_invoice.return_value = (
            self.preview_invoice,
            self.preview_items,
        )

        response = self.client.get(self.preview_url())

        # Not assertStatusCode: the PDF body is binary and that helper decodes it as UTF-8.
        self.assertEqual(200, response.status_code)

    @patch.object(MemberInvoiceOverviewService, "build_preview_invoice", autospec=True)
    def test_get_noInvoiceToPreview_returns404(self, mock_build_preview_invoice):
        self.client.force_login(self.member)
        mock_build_preview_invoice.return_value = (None, [])

        response = self.client.get(self.preview_url())

        self.assertStatusCode(response, 404)

    def test_get_unknownPurpose_returns404(self):
        self.client.force_login(self.member)

        response = self.client.get(self.preview_url(purpose="not_a_purpose"))

        self.assertStatusCode(response, 404)

    def test_get_periodStartIsNotADate_returns404(self):
        self.client.force_login(self.member)

        response = self.client.get(
            reverse(
                "invoice:invoice_potential_preview",
                args=[self.member.id, INVOICE_PURPOSE_PRODUCT_CONTRACTS, "02.01.2026"],
            )
        )

        self.assertStatusCode(response, 404)
