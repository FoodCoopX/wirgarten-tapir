import datetime

from tapir.utils.services.share_importer import ShareImporter
from tapir.wirgarten.models import CoopShareTransaction, Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import CoopShareTransactionFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestCreateOrUpdatePaymentIfNecessary(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_createOrUpdatePaymentIfNecessary_currentPurchaseHasPayment_keepsExistingPayment(
        self,
    ):
        mock_timezone(test=self, now=datetime.datetime(2026, 11, 5, 12))
        self._set_parameter(key=ParameterKeys.PAYMENT_DUE_DAY, value=15)
        transaction = CoopShareTransactionFactory.create(
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
            valid_at=datetime.date(2026, 11, 5),
            quantity=2,
            share_price=50,
        )
        payment = PaymentFactory.create(
            coop_share_transaction=transaction,
            due_date=datetime.date(2026, 11, 15),
            amount=100,
        )

        updated = ShareImporter.create_or_update_payment_if_necessary(
            transaction=transaction
        )

        self.assertFalse(updated)
        self.assertEqual(
            [payment.pk], list(Payment.objects.values_list("pk", flat=True))
        )
