from django.urls import reverse

from tapir.invoice.config import INVOICE_STATUS_CANCELLED
from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceListApiViewGet(InvoiceViewsTestBase):
    def test_get_asMember_returnsOnlyOwnInvoices(self):
        member = MemberFactory.create(is_superuser=False)
        own_invoice = self.build_invoice(member=member)
        self.build_invoice(MemberFactory.create(), number="RE-20260002")
        self.client.force_login(member)

        response = self.client.get(reverse("invoice:invoice_api_list"))

        self.assertStatusCode(response, 200)
        self.assertEqual([own_invoice.id], [row["id"] for row in response.data])

    def test_get_asAdmin_seesOnlyOwnInvoices(self):
        admin = MemberFactory.create(is_superuser=True)
        own_invoice = self.build_invoice(member=admin)
        self.build_invoice(MemberFactory.create(), number="RE-20260002")
        self.client.force_login(admin)

        response = self.client.get(reverse("invoice:invoice_api_list"))

        self.assertStatusCode(response, 200)
        self.assertEqual([own_invoice.id], [row["id"] for row in response.data])

    def test_get_cancelledInvoice_isStillListed(self):
        member = MemberFactory.create(is_superuser=False)
        cancelled_invoice = self.build_invoice(
            member=member, status=INVOICE_STATUS_CANCELLED
        )
        self.client.force_login(member)

        response = self.client.get(reverse("invoice:invoice_api_list"))

        self.assertStatusCode(response, 200)
        self.assertEqual([cancelled_invoice.id], [row["id"] for row in response.data])

    def test_get_memberWithoutOwnPaymentsPermission_returns403(self):
        self._set_parameter(ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, False)
        member = MemberFactory.create(is_superuser=False)
        self.build_invoice(member=member)
        self.client.force_login(member)

        response = self.client.get(reverse("invoice:invoice_api_list"))

        self.assertStatusCode(response, 403)
