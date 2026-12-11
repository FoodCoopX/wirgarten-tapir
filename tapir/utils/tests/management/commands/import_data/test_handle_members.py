from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command

from tapir.wirgarten.models import ExportedFile, PaymentTransaction
from tapir.wirgarten.tests.factories import PaymentTransactionFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestHandleMembers(TapirIntegrationTest):
    def test_handle_deleteAll_deletesPaymentTransactionsAndTheirFiles(self):
        PaymentTransactionFactory.create(type="Verträge")
        PaymentTransactionFactory.create(type="Genossenschaftsanteile")

        with TemporaryDirectory() as directory:
            path = Path(directory, "members.csv")
            path.write_text("Nr;Nachname\n")
            call_command(
                "import-data", "--type", "members", "--file", str(path), "--delete-all"
            )

        self.assertFalse(PaymentTransaction.objects.exists())
        self.assertFalse(ExportedFile.objects.exists())
