from django.urls import reverse

from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestExportedFilesListView(TapirIntegrationTest):
    def test_get_normalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self.client.get(reverse("wirgarten:exported_files_list"))

        self.assertStatusCode(response, 403)
