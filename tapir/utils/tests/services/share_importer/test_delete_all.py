from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.utils.services.share_importer import ShareImporter
from tapir.wirgarten.models import (
    CoopShareTransaction,
    ExportedFile,
    Payment,
    PaymentTransaction,
)
from tapir.wirgarten.tests.factories import CoopShareTransactionFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestDeleteAll(TapirIntegrationTest):
    def test_deleteAll_default_deletesSharesWithTheirPaymentsTransactionsAndFiles(
        self,
    ):
        transaction = CoopShareTransactionFactory.create()
        share_payment = PaymentFactory.create(
            coop_share_transaction=transaction,
            type=PAYMENT_TYPE_COOP_SHARES,
            transaction__type=PAYMENT_TYPE_COOP_SHARES,
        )
        PaymentFactory.create(
            coop_share_transaction=None,
            type=PAYMENT_TYPE_COOP_SHARES,
            transaction=None,
        )
        contract_payment = PaymentFactory.create(
            type="Gemüse", transaction__type="Verträge"
        )

        ShareImporter.delete_all()

        self.assertFalse(CoopShareTransaction.objects.exists())
        self.assertEqual(
            [contract_payment.id], list(Payment.objects.values_list("id", flat=True))
        )
        self.assertEqual(
            [contract_payment.transaction_id],
            list(PaymentTransaction.objects.values_list("id", flat=True)),
        )
        self.assertFalse(
            ExportedFile.objects.filter(
                id__in=[
                    share_payment.transaction.csv_file_id,
                    share_payment.transaction.xml_file_id,
                ]
            ).exists()
        )
        self.assertEqual(
            2,
            ExportedFile.objects.filter(
                id__in=[
                    contract_payment.transaction.csv_file_id,
                    contract_payment.transaction.xml_file_id,
                ]
            ).count(),
        )
