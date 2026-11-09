from django.urls import reverse
from rest_framework import status

from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestPaymentTransactionListView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_get_loggedInAsNormalUser_returns403(self):
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)

        response = self.client.get(reverse("payments:payment_transaction_list"))

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_loggedInAsAdmin_invoicingOn_titleNamesTheTransfersToo(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)

        response = self.client.get(reverse("payments:payment_transaction_list"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertIn("Lastschriften & Überweisungen - ", response.content.decode())

    def test_get_loggedInAsAdmin_invoicingOff_titleNamesOnlyTheDirectDebits(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

        response = self.client.get(reverse("payments:payment_transaction_list"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertIn("Lastschriften - ", response.content.decode())
        self.assertNotIn("Überweisungen", response.content.decode())
