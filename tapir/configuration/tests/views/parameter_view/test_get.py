from django.test import override_settings
from django.urls import reverse

from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestParameterViewGet(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    @override_settings(INVOICE_MODULE_ENABLED=True)
    def test_get_asAdmin_invoiceCategoryHasAHelpButtonInsteadOfTheBlueAlert(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("configuration:parameters"))

        self.assertStatusCode(response, 200)
        content = response.content.decode()
        # The former blue alert box is gone; the explanation now lives in the "?" button next to
        # the category heading (and is still translated, so its text must still be in the markup).
        self.assertNotIn("alert alert-info", content)
        self.assertIn("help-button", content)
        self.assertIn("Steuer- und Rechnungsparameter", content)
