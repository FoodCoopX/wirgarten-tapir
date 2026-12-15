from tapir.payments.services.payment_transaction_deleter import (
    PaymentTransactionDeleter,
)
from tapir.wirgarten.models import ExportedFile, PaymentTransaction
from tapir.wirgarten.tests.factories import (
    ExportedFileFactory,
    PaymentTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestDeleteWithFiles(TapirIntegrationTest):
    def test_deleteWithFiles_default_deletesGivenTransactionsAndTheirFilesOnly(
        self,
    ):
        PaymentTransactionFactory.create(type="A")
        PaymentTransactionFactory.create(type="A", xml_file=None)
        kept = PaymentTransactionFactory.create(type="B")
        unrelated_file = ExportedFileFactory.create()

        PaymentTransactionDeleter.delete_with_files(
            transactions=PaymentTransaction.objects.filter(type="A")
        )

        self.assertEqual(
            [kept.id], list(PaymentTransaction.objects.values_list("id", flat=True))
        )
        self.assertCountEqual(
            [kept.csv_file_id, kept.xml_file_id, unrelated_file.id],
            ExportedFile.objects.values_list("id", flat=True),
        )
