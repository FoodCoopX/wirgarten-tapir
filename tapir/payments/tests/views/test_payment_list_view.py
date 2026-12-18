"""The admin payments page shell: the React island renders the list from the API."""

from django.urls import reverse

from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestPaymentListView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_get_asAdmin_rendersTheReactIslandForThePaymentsTab(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        self.assertIn("Zahlungen - ", content)
        self.assertIn(">Finanzen<", content)
        self.assertIn('id="payment_list"', content)
        self.assertIn('data-kind="payments"', content)
        self.assertNotContains(response, "filter-form")

    def test_get_asAdmin_rendersTheReactIslandForThePayoutsTab(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list_payouts"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        self.assertIn("Auszahlungen - ", content)
        self.assertIn('id="payment_list"', content)
        self.assertIn('data-kind="payouts"', content)

    def test_creditList_redirectsToTheCombinedList(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:credit_list"))

        self.assertRedirects(
            response,
            reverse("payments:payment_list"),
            status_code=301,
            fetch_redirect_response=False,
        )

    def test_get_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("payments:payment_list"))

        self.assertStatusCode(response, 403)
