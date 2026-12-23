from django.test import RequestFactory, override_settings
from django.urls import reverse
from rest_framework import status

from tapir.payments.views import PaymentTransactionsListView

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

    def test_get_loggedInAsNormalUser_payoutPage_returns403(self):
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)

        response = self.client.get(reverse("payments:payment_transaction_list_payouts"))

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_loggedInAsAdmin_directDebitsPage_hasTitleAndKind(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)

        response = self.client.get(reverse("payments:payment_transaction_list"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        content = response.content.decode()
        self.assertIn("Lastschriften - ", content)
        # The export action buttons exist only on the direct debit page: the React component
        # renders them based on this kind marker.
        self.assertIn('data-kind="direct_debit"', content)

    def test_get_loggedInAsAdmin_invoicingOff_directDebitsTitleUnchanged(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

        response = self.client.get(reverse("payments:payment_transaction_list"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertIn("Lastschriften - ", response.content.decode())

    @override_settings(DEBUG=False)
    def test_get_loggedInAsAdmin_production_hidesTheRebuildButton(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_transaction_list"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertIn('data-debug="False"', response.content.decode())

    @override_settings(DEBUG=True)
    def test_get_debugInstance_passesTheDebugFlagToTheList(self):
        # The template's debug banner needs parameters that only a debug instance imports, so the
        # flag is checked on the context instead of rendering the page.
        view = PaymentTransactionsListView()
        view.request = RequestFactory().get(
            reverse("payments:payment_transaction_list")
        )

        self.assertTrue(view.get_context_data()["debug"])

    def test_get_loggedInAsAdmin_payoutsPage_hasTitleAndKind(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)

        response = self.client.get(reverse("payments:payment_transaction_list_payouts"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        content = response.content.decode()
        self.assertIn("Überweisungen - ", content)
        # The export action buttons (rebuild, banking data, exclusions) are reserved for the
        # direct debits, so the payout page marks its kind accordingly.
        self.assertIn('data-kind="payout"', content)

    def test_get_loggedInAsAdmin_invoicingOff_payoutsTitleUnchanged(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

        response = self.client.get(reverse("payments:payment_transaction_list_payouts"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertIn("Überweisungen - ", response.content.decode())
