from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command

from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.wirgarten.models import ExportedFile, PaymentTransaction
from tapir.wirgarten.tests.factories import PaymentTransactionFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestHandleSubscriptions(TapirIntegrationTest):
    def test_handle_deleteAll_deletesContractTransactionsAndTheirFilesOnly(self):
        PaymentTransactionFactory.create(type="Verträge")
        share_transaction = PaymentTransactionFactory.create(
            type=PAYMENT_TYPE_COOP_SHARES
        )

        with TemporaryDirectory() as directory:
            path = Path(directory, "subscriptions.csv")
            path.write_text("Email;Mitgliedernummer\n")
            call_command(
                "import-data",
                "--type",
                "subscriptions",
                "--file",
                str(path),
                "--delete-all",
            )

        self.assertEqual(
            [share_transaction.id],
            list(PaymentTransaction.objects.values_list("id", flat=True)),
        )
        self.assertCountEqual(
            [share_transaction.csv_file_id, share_transaction.xml_file_id],
            ExportedFile.objects.values_list("id", flat=True),
        )
