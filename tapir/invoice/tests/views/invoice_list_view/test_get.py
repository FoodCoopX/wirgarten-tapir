from django.urls import reverse

from tapir.invoice.config import INVOICE_STATUS_CANCELLED
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceListViewGet(InvoiceViewsTestBase):
    def test_get_anonymousUser_redirectsToLogin(self):
        response = self.client.get(reverse("invoice:invoice_list"))

        self.assertStatusCode(response, 302)
        self.assertIn("/accounts/", response["Location"])

    def test_get_memberSeesOnlyOwnInvoices(self):
        member = MemberFactory.create(is_superuser=False)
        own_invoice = self.build_invoice(member=member, number="RE-20260001")
        self.build_invoice(MemberFactory.create(), number="RE-20260002")
        self.client.force_login(member)

        response = self.client.get(reverse("invoice:invoice_list"))

        self.assertStatusCode(response, 200)
        self.assertEqual([own_invoice], list(response.context["invoices"]))

    def test_get_memberSeesOnlyOwnInvoice_membersMayNotSeePayments_returns403(self):
        member = MemberFactory.create(is_superuser=False)
        self.build_invoice(member=member)
        self._set_parameter(ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, False)
        self.client.force_login(member)

        response = self.client.get(reverse("invoice:invoice_list"))

        self.assertStatusCode(response, 403)

    def test_get_cancelledInvoice_isStillListed(self):
        member = MemberFactory.create(is_superuser=False)
        cancelled_invoice = self.build_invoice(
            member=member, status=INVOICE_STATUS_CANCELLED
        )
        self.client.force_login(member)

        response = self.client.get(reverse("invoice:invoice_list"))

        self.assertStatusCode(response, 200)
        self.assertEqual([cancelled_invoice], list(response.context["invoices"]))
        self.assertContains(response, cancelled_invoice.number)
