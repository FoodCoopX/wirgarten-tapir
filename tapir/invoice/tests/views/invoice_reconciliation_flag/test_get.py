from django.urls import reverse

from tapir.invoice.tests.views.base import InvoiceViewsTestBase
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory


class TestInvoiceReconciliationFlag(InvoiceViewsTestBase):
    def setUp(self):
        super().setUp()
        self._set_parameter(ParameterKeys.INVOICE_RECONCILIATION_ENABLED, False)
        self.client.force_login(MemberFactory.create(is_superuser=True))

    def test_flagOff_returns404(self):
        response = self.client.get(reverse("invoice:invoice_reconciliation"))

        self.assertStatusCode(response, 404)

    def test_flagOn_returns200(self):
        self._set_parameter(ParameterKeys.INVOICE_RECONCILIATION_ENABLED, True)

        response = self.client.get(reverse("invoice:invoice_reconciliation"))

        self.assertStatusCode(response, 200)
