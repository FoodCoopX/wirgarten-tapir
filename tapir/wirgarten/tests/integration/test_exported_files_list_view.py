from django.urls import reverse

from tapir.invoice.tests.factories import InvoiceFactory
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import ExportedFileFactory, MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestExportedFilesListView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_get_normalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self.client.get(reverse("wirgarten:exported_files_list"))

        self.assertStatusCode(response, 403)

    def test_get_admin_listsRegularExportsWithoutInvoicePdfs(self):
        regular_file = ExportedFileFactory.create(file=b"regular")
        invoice_pdf = ExportedFileFactory.create(file=b"invoice")
        InvoiceFactory.create(pdf_file=invoice_pdf)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("wirgarten:exported_files_list"))

        self.assertStatusCode(response, 200)
        object_list = list(response.context["object_list"])
        self.assertIn(regular_file, object_list)
        self.assertNotIn(invoice_pdf, object_list)
