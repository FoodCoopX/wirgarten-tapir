from django.urls import reverse
from rest_framework import status

from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestJasminHomeView(TapirIntegrationTest):
    def test_get_default_servesJasminsFrontend(self):
        response = self.client.get(reverse("jasmin_home"))

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertTemplateUsed(response, "jasmin-dist/dist/index.html")
