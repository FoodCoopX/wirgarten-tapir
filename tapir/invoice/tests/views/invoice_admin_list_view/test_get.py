import datetime
import re
from decimal import Decimal
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_DRAFT,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.filters import InvoiceFilter
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.wirgarten.models import Payment
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import (
    MandateReferenceFactory,
    MemberFactory,
    PaymentFactory,
    ProductTypeFactory,
)


class TestInvoiceAdminListViewGet(InvoiceViewsTestBase):
    def test_get_asAdmin_filtersByMonthOfAnyYear(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.build_invoice(
            number="RE-20260002", period_start=datetime.date(year=2026, month=2, day=1)
        )
        self.build_invoice(
            number="RE-20250003", period_start=datetime.date(year=2025, month=1, day=1)
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_admin_list"),
            {"month": "1"},
        )

        self.assertStatusCode(response, 200)
        self.assertCountEqual(
            ["RE-20260001", "RE-20250003"],
            [row["invoice"].number for row in response.context["invoice_rows"]],
        )

    def test_get_asAdmin_filtersByYear(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.build_invoice(
            number="RE-20250003", period_start=datetime.date(year=2025, month=1, day=1)
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_admin_list"), {"year": "2026"}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            ["RE-20260001"],
            [row["invoice"].number for row in response.context["invoice_rows"]],
        )

    def test_get_asAdmin_yearDropdown_offersOnlyTheYearsThatOccur(self):
        self.build_invoice(period_start=datetime.date(year=2026, month=1, day=1))
        self.build_invoice(
            number="RE-20250003", period_start=datetime.date(year=2025, month=1, day=1)
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        # The year dropdown is built from the data, newest first, and only offers years that occur.
        choices = dict(response.context["filter"].filters["year"].extra["choices"])
        self.assertEqual([2026, 2025], list(choices.keys()))

    def test_get_asAdmin_emailIsNotASortOption(self):
        self.build_invoice(member=MemberFactory.create(email="a@example.com"))
        self.build_invoice(
            member=MemberFactory.create(email="b@example.com"),
            number="RE-20260002",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        choices = dict(response.context["filter"].filters["o"].extra["choices"])
        # The email column and its sort option have been removed from the invoice list.
        self.assertNotIn("member__email", choices)
        # Without a sort the default ordering applies: both invoices are listed.
        self.assertEqual(2, response.context["invoice_count"])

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

        response = self.client.get(
            reverse("invoice:invoice_admin_list"), {"o": "-item_count"}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [two_items, one_item],
            [row["invoice"] for row in response.context["invoice_rows"]],
        )

    def test_get_asAdmin_everySortHeaderHasAnOrderingChoice(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        choices = dict(response.context["filter"].filters["o"].extra["choices"])
        headers = re.findall(r'data-sort="([^"]+)"', response.content.decode())
        self.assertTrue(headers)
        for header in headers:
            self.assertIn(header, choices)

    def test_monthChoices_areGerman(self):
        choices = dict(InvoiceFilter.base_filters["month"].extra["choices"])

        self.assertEqual("Januar", str(choices[1]))
        self.assertEqual("Dezember", str(choices[12]))

    def test_get_asAdmin_showsTheDocumentStatusAndThePageName(self):
        sent_invoice = self.build_invoice(number="RE-STATUS-SENT")
        sent_invoice.status = INVOICE_STATUS_SENT
        sent_invoice.sent_at = datetime.datetime(
            year=2026, month=1, day=2, tzinfo=datetime.timezone.utc
        )
        sent_invoice.save(update_fields=["status", "sent_at"])
        created_invoice = self.build_invoice(number="RE-STATUS-CREATED")
        created_invoice.status = INVOICE_STATUS_CREATED
        created_invoice.save(update_fields=["status"])
        cancelled_invoice = self.build_invoice(number="RE-STATUS-CANCELLED")
        cancelled_invoice.status = INVOICE_STATUS_CANCELLED
        cancelled_invoice.save(update_fields=["status"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        self.assertIn("Versendet", content)
        self.assertIn("Erstellt", content)
        self.assertIn("Storniert", content)
        # The invoices tab is a separate page: its title no longer mentions the credit notes.
        self.assertIn("Rechnungen - ", content)
        self.assertIn(">Finanzen<", content)
        self.assertRegex(
            content,
            r'aria-current="page"\s+href="[^"]+">\s*<span[^>]*>[^<]*</span>\s*'
            r"<span[^>]*>Rechnungen</span>\s*</a>",
        )
        self.assertIn("02.01.2026", content)
        self.assertNotIn("{%", content)

    def test_get_asAdmin_filtersByDocumentType(self):
        self.build_invoice(number="RE-A")
        credit_note = self.build_invoice(
            number="GU-A", document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_admin_list"),
            {"document_type": INVOICE_DOCUMENT_TYPE_CREDIT_NOTE},
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [credit_note],
            [row["invoice"] for row in response.context["invoice_rows"]],
        )
        choices = dict(
            response.context["filter"].filters["document_type"].extra["choices"]
        )
        self.assertEqual(
            {
                INVOICE_DOCUMENT_TYPE_INVOICE: "Rechnung",
                INVOICE_DOCUMENT_TYPE_CREDIT_NOTE: "Gutschrift",
            },
            choices,
        )

    def test_get_asAdmin_invoicesTab_showsOnlyTheInvoicesAndTheirColumn(self):
        invoice = self.build_invoice(number="RE-A")
        self.build_invoice(
            number="GU-A", document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        # The credit note lives on its own tab: the invoices page lists only the invoice.
        self.assertEqual(
            [invoice],
            [row["invoice"] for row in response.context["invoice_rows"]],
        )
        row = response.context["invoice_rows"][0]
        self.assertEqual(Decimal("107.00"), row["invoice_amount"])
        self.assertIsNone(row["credit_note_amount"])
        content = response.content.decode()
        self.assertIn('data-sort="invoice_total"', content)
        self.assertNotIn('data-sort="credit_note_total"', content)
        self.assertNotIn("{%", content)

    def test_get_asAdmin_creditNotesTab_showsOnlyTheCreditNotesAndTheirColumn(self):
        self.build_invoice(number="RE-A")
        credit_note = self.build_invoice(
            number="GU-A", document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        credit_note.items.update(
            amount_net=Decimal("-107.00"), amount_gross=Decimal("-107.00")
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_credit_note_admin_list"))

        self.assertStatusCode(response, 200)
        # The invoice lives on its own tab: the credit notes page lists only the credit note.
        self.assertEqual(
            [credit_note],
            [row["invoice"] for row in response.context["invoice_rows"]],
        )
        row = response.context["invoice_rows"][0]
        self.assertIsNone(row["invoice_amount"])
        self.assertEqual(Decimal("107.00"), row["credit_note_amount"])
        content = response.content.decode()
        self.assertIn('data-sort="credit_note_total"', content)
        self.assertNotIn('data-sort="invoice_total"', content)
        self.assertNotIn("{%", content)

    def test_get_asAdmin_unitPriceGross_followsTheNetUnitPrice(self):
        invoice = self.build_invoice()
        InvoiceItem.objects.filter(invoice=invoice).update(
            quantity=Decimal("6.00"),
            unit_price_net=Decimal("33.33"),
            amount_net=Decimal("200.00"),
            amount_gross=Decimal("214.00"),
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        row = response.context["invoice_rows"][0]
        self.assertEqual(Decimal("35.66"), row["items"][0]["unit_price_gross"])

    def test_get_asAdmin_filterOffersOnlyUsedStatuses(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        choices = dict(response.context["filter"].filters["status"].extra["choices"])
        self.assertEqual(
            {
                INVOICE_STATUS_CANCELLED: "Storniert",
                INVOICE_STATUS_CREATED: "Erstellt",
                INVOICE_STATUS_SENT: "Versendet",
            },
            choices,
        )
        self.assertNotIn(INVOICE_STATUS_DRAFT, choices)

    def test_get_asAdmin_statusFilterAndColumn_explainTheStatuses(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        # The status column header and the status filter field each carry the help tooltip.
        self.assertEqual(
            2, content.count(f'title="{response.context["status_filter_help"]}"')
        )
        self.assertIn('data-sort="status"', content)

    def test_get_asAdmin_headingAndContractsColumn_explainThemselves(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        # The heading no longer needs a help button and modal: the explanation sits next to it.
        self.assertIn(f'title="{response.context["list_help"]}"', content)
        self.assertNotContains(response, "Was zeigt diese Liste?")
        self.assertIn(f'title="{response.context["contracts_column_help"]}"', content)
        # The filters apply on every change, so there is no explicit search button.
        self.assertNotContains(response, ">Suchen<")

    def test_get_asAdmin_filtersByCancelledStatus(self):
        cancelled_invoice = self.build_invoice(number="RE-CANCELLED")
        cancelled_invoice.status = INVOICE_STATUS_CANCELLED
        cancelled_invoice.save(update_fields=["status"])
        self.build_invoice(number="RE-SENT", status=INVOICE_STATUS_SENT)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("invoice:invoice_admin_list"),
            {"status": INVOICE_STATUS_CANCELLED},
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [cancelled_invoice],
            [row["invoice"] for row in response.context["invoice_rows"]],
        )

    def test_get_asAdmin_setsTheActionDataAttributes(self):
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

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        created_row = self._get_invoice_row(content, created_invoice)
        self.assertIn('data-deletable="true"', created_row)
        self.assertIn('data-cancellable="true"', created_row)
        self.assertIn('data-reissuable="false"', created_row)
        self.assertIn('data-has-credit-note="false"', created_row)
        sent_row = self._get_invoice_row(content, sent_invoice)
        self.assertIn('data-deletable="false"', sent_row)
        self.assertIn('data-cancellable="true"', sent_row)
        self.assertIn('data-has-credit-note="false"', sent_row)
        credited_row = self._get_invoice_row(content, credited_invoice)
        self.assertIn('data-deletable="false"', credited_row)
        self.assertIn('data-cancellable="false"', credited_row)
        self.assertIn('data-reissuable="false"', credited_row)
        self.assertIn('data-has-credit-note="true"', credited_row)
        cancelled_row = self._get_invoice_row(content, cancelled_invoice)
        self.assertIn('data-deletable="true"', cancelled_row)
        self.assertIn('data-cancellable="false"', cancelled_row)
        reissuable_row = self._get_invoice_row(content, reissuable_invoice)
        self.assertIn('data-reissuable="true"', reissuable_row)
        self.assertIn('id="invoice-action-modal"', content)
        self.assertNotIn("Storno-Gutschrift automatisch erzeugen?", content)

    def _get_invoice_row(self, content: str, invoice: Invoice) -> str:
        # The list has no per-row checkboxes: a row is selected by clicking it, and its action
        # permissions are read from the data attributes on the ``<tr>``.
        match = re.search(
            rf'<tr[^>]*data-invoice-id="{re.escape(invoice.id)}"[^>]*>', content
        )
        self.assertIsNotNone(match)
        return match.group(0)

    def test_get_asAdmin_everyHeaderIsSortable(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        head = content.split("<thead", 1)[1].split("</thead>", 1)[0]
        headers = re.findall(r"<th([^>]*)>(.*?)</th>", head, re.S)
        unsortable = [
            re.sub(r"<[^>]+>", "", cell).strip()
            for attributes, cell in headers
            if re.sub(r"<[^>]+>", "", cell).strip() and "data-sort=" not in attributes
        ]
        self.assertEqual([], unsortable)

    def test_get_asAdmin_linksThePositionsToThePaymentsAndTheContractsToTheirOwnColumn(
        self,
    ):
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

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 200)
        row = response.context["invoice_rows"][0]
        # The position links to the payments behind it, filtered by member, period and type.
        payments_url = row["items"][0]["payments_url"]
        self.assertIn(reverse("payments:payment_list"), payments_url)
        self.assertIn(f"member={member.id}", payments_url)
        self.assertIn(f"type={product_type.name}", payments_url)
        self.assertIn(f"month={invoice.period_start.month}", payments_url)
        # The contract list has its own column, filtered by member and product type.
        contract_url = row["contract_links"][0]["url"]
        self.assertIn(reverse("wirgarten:subscription_list"), contract_url)
        self.assertIn(f"product__type={product_type.id}", contract_url)
        # The list pages like the payments list.
        self.assertEqual(50, response.context["paginator"].per_page)

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("invoice:invoice_admin_list"))

        self.assertStatusCode(response, 403)
