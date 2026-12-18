"""The member payments list: the member level next to the transaction list."""

import datetime
import re
from decimal import Decimal
from unittest.mock import patch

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
from tapir.wirgarten.models import MandateReference
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    PaymentFactory,
)
from tapir.wirgarten.models import Payment
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestPaymentListView(TapirIntegrationTest):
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

    def test_get_asAdmin_showsThePaymentsWithCountAndSum(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 200)
        self.assertEqual(1, response.context["payment_count"])
        self.assertEqual(Decimal("12.50"), response.context["payment_sum"])

    def test_get_asAdmin_paymentsPage_showsOnlyTheDebitsAndTheirSum(self):
        credit = MemberCreditFactory.create(
            member=self.member,
            due_date=datetime.date(year=2026, month=1, day=10),
            amount=Decimal("30.00"),
            purpose="Joker-Gutschrift",
            comment="Kommentar zur Gutschrift",
        )
        payout = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("-30.00"),
            due_date=datetime.date(year=2026, month=1, day=10),
            status=Payment.PaymentStatus.OPEN,
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment", "updated_at"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 200)
        # The payout lives on its own tab: the payments page shows only the debit.
        self.assertEqual(
            [self.payment.id],
            [row["payment"].id for row in response.context["payment_rows"]],
        )
        self.assertEqual(1, response.context["payment_count"])
        self.assertEqual(Decimal("12.50"), response.context["payment_sum"])
        self.assertEqual(Decimal("0.00"), response.context["payout_sum"])
        content = response.content.decode()
        self.assertIn("Zahlungen - ", content)
        self.assertIn(">Finanzen<", content)
        # The payouts tab has its own columns, so only the debit column headers appear here.
        self.assertIn('data-sort="invoice_total"', content)
        self.assertNotIn('data-sort="credit_total"', content)
        self.assertNotIn("show_iban", content)
        # The credit actions exist only on the payouts tab; the shared modals stay in the markup.
        self.assertNotIn('id="credit_create_button"', content)
        self.assertNotIn('id="credit_paid_button"', content)
        self.assertRegex(
            content,
            r'aria-current="page"\s+href="[^"]+">\s*<span[^>]*>[^<]*</span>\s*'
            r"<span[^>]*>Zahlungen</span>\s*</a>",
        )

    def test_get_asAdmin_payoutsPage_showsOnlyThePayoutsAndTheirSum(self):
        credit = MemberCreditFactory.create(
            member=self.member,
            due_date=datetime.date(year=2026, month=1, day=10),
            amount=Decimal("30.00"),
            purpose="Joker-Gutschrift",
            comment="Kommentar zur Gutschrift",
        )
        payout = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("-30.00"),
            due_date=datetime.date(year=2026, month=1, day=10),
            status=Payment.PaymentStatus.OPEN,
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment", "updated_at"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list_payouts"))

        self.assertStatusCode(response, 200)
        # The debit lives on its own tab: the payouts page shows only the payout.
        self.assertEqual(
            [payout.id],
            [row["payment"].id for row in response.context["payment_rows"]],
        )
        self.assertEqual(1, response.context["payment_count"])
        self.assertEqual(Decimal("0.00"), response.context["payment_sum"])
        self.assertEqual(Decimal("30.00"), response.context["payout_sum"])
        row = self._row_for(response, payout)
        self.assertTrue(row["is_payout"])
        self.assertEqual(credit, row["credit"])
        self.assertEqual("Joker-Gutschrift", row["purpose"])
        self.assertEqual("Kommentar zur Gutschrift", row["comment"])
        # Without a credit note the payout amount is still the credit amount.
        self.assertEqual(Decimal("30.00"), row["credit_total"])
        content = response.content.decode()
        self.assertIn("Auszahlungen - ", content)
        self.assertIn(">Finanzen<", content)
        # The payments tab has its own columns, so only the payout column headers appear here.
        self.assertIn('data-sort="credit_total"', content)
        self.assertNotIn('data-sort="invoice_total"', content)
        self.assertNotIn("show_iban", content)
        self.assertIn("Gutschrift erstellen", content)
        self.assertRegex(
            content,
            r'aria-current="page"\s+href="[^"]+">\s*<span[^>]*>[^<]*</span>\s*'
            r"<span[^>]*>Auszahlungen</span>\s*</a>",
        )

    def test_get_asAdmin_offersAllPaymentStatusesInTheFilter(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 200)
        choices = dict(response.context["filter"].filters["status"].extra["choices"])
        self.assertEqual(
            {
                Payment.PaymentStatus.OPEN: "Offen",
                Payment.PaymentStatus.EXPORTED: "An Bank gemeldet",
                Payment.PaymentStatus.PAID: "Bezahlt",
            },
            choices,
        )

    def test_get_asAdmin_paymentsPage_typeFilter_omitsThePayoutType(self):
        credit = MemberCreditFactory.create(
            member=self.member,
            due_date=datetime.date(year=2026, month=1, day=10),
            amount=Decimal("30.00"),
            purpose="Joker-Gutschrift",
            comment="Kommentar zur Gutschrift",
        )
        payout = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("-30.00"),
            due_date=datetime.date(year=2026, month=1, day=10),
            status=Payment.PaymentStatus.OPEN,
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment", "updated_at"])
        PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("4.00"),
            type="Wartezeit-Gutschrift",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 200)
        choices = dict(response.context["filter"].filters["type"].extra["choices"])
        # The payout lives on its own tab, so the type filter must not offer it here: it must not
        # offer a type whose rows never appear on this tab.
        self.assertNotIn(payments_config.PAYMENT_TYPE_CREDIT_PAYOUT, choices)
        self.assertIn("Wartezeit-Gutschrift", choices)

    def test_get_asAdmin_payoutsPage_typeFilter_offersOnlyThePayoutType(self):
        credit = MemberCreditFactory.create(
            member=self.member,
            due_date=datetime.date(year=2026, month=1, day=10),
            amount=Decimal("30.00"),
            purpose="Joker-Gutschrift",
            comment="Kommentar zur Gutschrift",
        )
        payout = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("-30.00"),
            due_date=datetime.date(year=2026, month=1, day=10),
            status=Payment.PaymentStatus.OPEN,
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment", "updated_at"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list_payouts"))

        self.assertStatusCode(response, 200)
        choices = dict(response.context["filter"].filters["type"].extra["choices"])
        self.assertEqual(
            {payments_config.PAYMENT_TYPE_CREDIT_PAYOUT: "Auszahlung"}, choices
        )

    def test_get_asAdmin_statusFilterAndColumn_explainTheStatuses(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        # The status column header and the status filter field each carry the help tooltip.
        self.assertEqual(
            2, content.count(f'title="{response.context["status_filter_help"]}"')
        )
        self.assertIn('data-sort="status"', content)

    def test_get_asAdmin_headingAndContractsColumn_explainThemselves(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        for url in (
            reverse("payments:payment_list"),
            reverse("payments:payment_list_payouts"),
        ):
            response = self.client.get(url)

            self.assertStatusCode(response, 200)
            content = response.content.decode()
            # The heading no longer needs a help button and modal: the explanation sits next to it.
            self.assertIn(f'title="{response.context["list_help"]}"', content)
            self.assertNotContains(response, "Was zeigt diese Liste?")
            self.assertIn(
                f'title="{response.context["contracts_column_help"]}"', content
            )
            # The filters apply on every change, so there is no explicit search button.
            self.assertNotContains(response, ">Suchen<")

    def test_creditList_redirectsToTheCombinedList(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:credit_list"))

        self.assertRedirects(
            response,
            reverse("payments:payment_list"),
            status_code=301,
            fetch_redirect_response=False,
        )

    def test_get_asAdmin_searchFindsCreditsByPurposeAndComment(self):
        credit = MemberCreditFactory.create(
            member=self.member,
            due_date=datetime.date(year=2026, month=1, day=10),
            amount=Decimal("30.00"),
            purpose="Sonderfall Suche",
            comment="Kommentar Suche",
        )
        payout = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("-30.00"),
            due_date=credit.due_date,
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment", "updated_at"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        # A credit is paid out, so its purpose and comment belong to the payouts tab.
        response = self.client.get(
            reverse("payments:payment_list_payouts"), {"search": "Sonderfall"}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(1, response.context["payment_count"])

    def test_get_asAdmin_memberFilter_showsOnlyThatMember(self):
        other_member = MemberFactory.create()
        other_reference = MandateReference.objects.create(
            ref="TEST-REF-2", member=other_member, start_ts=timezone.now()
        )
        PaymentFactory.create(mandate_ref=other_reference, amount=Decimal("3.00"))
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(
            reverse("payments:payment_list"), {"member": self.member.id}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(1, response.context["payment_count"])
        self.assertEqual(Decimal("12.50"), response.context["payment_sum"])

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

        response = self.client.get(
            reverse("payments:payment_list"), {"type": "Wartezeit-Gutschrift"}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(1, response.context["payment_count"])
        self.assertEqual(Decimal("4.00"), response.context["payment_sum"])

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 403)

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
            # A number of its own per note: the tests of this class build several of them.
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
        credit = MemberCreditFactory.create(
            member=self.member,
            due_date=datetime.date(year=2026, month=1, day=10),
            amount=Decimal("30.00"),
            source="Ernteanteile",
            settled_on=timezone.now(),
        )
        payout = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("-30.00"),
            due_date=datetime.date(year=2026, month=1, day=10),
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment"])
        credit_note = self.build_credit_note(credit=credit, payment=payout)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        # The payout lives on the payouts tab.
        response = self.client.get(reverse("payments:payment_list_payouts"))

        self.assertStatusCode(response, 200)
        row = self._row_for(response, payout)
        # The GU position links the payout; the payout itself is not billed by a normal invoice.
        self.assertIsNone(row["invoice"])
        self.assertEqual([credit_note], row["credit_notes"])
        self.assertEqual(Decimal("0.00"), row["invoice_total"])
        self.assertEqual(Decimal("30.00"), row["credit_total"])

    def test_get_asAdmin_debitIsNotCreditedByAPayout(self):
        self.build_invoice_for_payment(payment=self.payment, amount=Decimal("12.50"))
        credit = MemberCreditFactory.create(
            member=self.member,
            due_date=datetime.date(year=2026, month=1, day=10),
            amount=Decimal("30.00"),
            source="Ernteanteile",
            settled_on=timezone.now(),
        )
        payout = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("-30.00"),
            due_date=datetime.date(year=2026, month=1, day=10),
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment"])
        self.build_credit_note(credit=credit, payment=payout)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 200)
        # The debit is billed in full and carries no credit; the refund has its own row.
        row = self._row_for(response, self.payment)
        self.assertEqual(Decimal("12.50"), row["invoice_total"])
        self.assertEqual(Decimal("0.00"), row["credit_total"])
        self.assertEqual([], row["credit_notes"])

    @patch(
        "tapir.core.templatetags.core.get_sidebar_link_groups",
        return_value=[],
    )
    def test_get_asAdmin_showsInvoiceAndCreditTotals(
        self, _mock_get_sidebar_link_groups
    ):
        payment = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("100.00"),
            due_date=datetime.date(year=2026, month=1, day=15),
            type="Ernteanteile",
            subscription_payment_range_start=datetime.date(year=2026, month=1, day=1),
            subscription_payment_range_end=datetime.date(year=2026, month=1, day=31),
        )
        self.build_invoice_for_payment(payment=payment, amount=Decimal("100.00"))
        credit = MemberCreditFactory.create(
            member=self.member,
            due_date=datetime.date(year=2026, month=1, day=10),
            amount=Decimal("30.00"),
            source="Ernteanteile",
            settled_on=timezone.now(),
        )
        payout = PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("-30.00"),
            due_date=datetime.date(year=2026, month=1, day=10),
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        credit.payout_payment = payout
        credit.save(update_fields=["payout_payment"])
        self.build_credit_note(credit=credit, payment=payout)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        payments_response = self.client.get(reverse("payments:payment_list"))
        payouts_response = self.client.get(reverse("payments:payment_list_payouts"))

        self.assertStatusCode(payments_response, 200)
        self.assertStatusCode(payouts_response, 200)
        # The billed debit carries no credit: its invoice and credit amounts on the payments tab.
        payments_row = self._row_for(payments_response, payment)
        self.assertEqual(Decimal("100.00"), payments_row["invoice_total"])
        self.assertEqual(Decimal("0.00"), payments_row["credit_total"])
        # The payout carries only its credit note: its amounts on the payouts tab.
        payout_row = self._row_for(payouts_response, payout)
        self.assertEqual(Decimal("0.00"), payout_row["invoice_total"])
        self.assertEqual(Decimal("30.00"), payout_row["credit_total"])
        content = payouts_response.content.decode()
        self.assertIn("30,00 €", content)

    def test_get_asAdmin_sortsByInvoiceNumberAndByTheComputedInvoiceTotal(self):
        admin = MemberFactory.create(is_superuser=True)
        self.client.force_login(admin)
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

        response = self.client.get(
            reverse("payments:payment_list"), {"o": "-invoice_total"}
        )
        ids_by_invoice_total = [
            row["payment"].id for row in response.context["payment_rows"]
        ]
        self.assertLess(
            ids_by_invoice_total.index(payment_b.id),
            ids_by_invoice_total.index(payment_a.id),
        )

        response = self.client.get(
            reverse("payments:payment_list"), {"o": "invoice_number"}
        )
        ids_by_number = [row["payment"].id for row in response.context["payment_rows"]]
        self.assertLess(
            ids_by_number.index(payment_a.id), ids_by_number.index(payment_b.id)
        )

    def test_get_asAdmin_rendersTheFilterFormWithTheSortField(self):
        # The shared sorting script writes into the ``o`` field of the filter form; without the form
        # (and therefore id_o) it throws on a page that has sort headers.
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        self.assertIn('id="filter-form"', content)
        self.assertIn('id="id_o"', content)

    def test_get_asAdmin_onlyTheContractColumnIsNotSortable(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        head = content.split("<thead", 1)[1].split("</thead>", 1)[0]
        headers = re.findall(r"<th([^>]*)>(.*?)</th>", head, re.S)
        unsortable = [
            re.sub(r"<[^>]+>", "", cell).strip()
            for attributes, cell in headers
            if re.sub(r"<[^>]+>", "", cell).strip() and "data-sort=" not in attributes
        ]
        # The help tooltip inside the header adds its icon name to the cell text.
        self.assertEqual(1, len(unsortable))
        self.assertTrue(unsortable[0].startswith("Verträge"))

    @staticmethod
    def _row_for(response, payment) -> dict:
        return next(
            row
            for row in response.context["payment_rows"]
            if row["payment"].id == payment.id
        )
