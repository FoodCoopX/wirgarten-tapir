import datetime
from decimal import Decimal

from django.urls import reverse

from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    PaymentFactory,
)


class TestInvoiceReconciliationView(InvoiceViewsTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(MemberFactory.create(is_superuser=True))

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("invoice:invoice_reconciliation"))

        self.assertStatusCode(response, 403)

    def test_get_onlyMismatches_skipsMatchingMembers(self):
        matching_member = MemberFactory.create()
        self.build_invoice(member=matching_member)
        PaymentFactory.create(
            mandate_ref__member=matching_member, amount=Decimal("107.00")
        )
        mismatching_member = MemberFactory.create()
        self.build_invoice(member=mismatching_member, number="RE-20260002")

        response = self.client.get(
            reverse("invoice:invoice_reconciliation"), {"only_mismatches": "1"}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [mismatching_member.id],
            [row["member"].id for row in response.context["rows"]],
        )

    def test_get_period_filtersTheRows(self):
        period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1),
            end_date=datetime.date(year=2026, month=12, day=31),
        )
        in_period = MemberFactory.create()
        self.build_invoice(member=in_period)
        out_of_period = MemberFactory.create()
        self.build_invoice(
            member=out_of_period,
            number="RE-20250003",
            period_start=datetime.date(year=2025, month=1, day=1),
        )

        response = self.client.get(
            reverse("invoice:invoice_reconciliation"), {"period": period.id}
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [in_period.id], [row["member"].id for row in response.context["rows"]]
        )

    def test_get_totals_sumTheRows(self):
        self.build_invoice()

        response = self.client.get(reverse("invoice:invoice_reconciliation"))

        self.assertStatusCode(response, 200)
        self.assertEqual(
            Decimal("107.00"), response.context["totals"]["invoices_total"]
        )
        self.assertEqual(Decimal("107.00"), response.context["totals"]["difference"])

    def test_get_unknownPeriod_returns404(self):
        response = self.client.get(
            reverse("invoice:invoice_reconciliation"), {"period": "does-not-exist"}
        )

        self.assertStatusCode(response, 404)
