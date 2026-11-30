import datetime

from tapir.associations.models import AssociationDepositTransaction
from tapir.associations.services.association_deposit_collection_service import (
    AssociationDepositCollectionService,
)
from tapir.payments.config import PAYMENT_TYPE_ASSOCIATION_DEPOSIT
from tapir.wirgarten.tests.factories import MemberFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestGetCollectableAmount(TapirIntegrationTest):
    def test_getCollectableAmount_mixedTransactions_countsOnlyUnscheduledOwnImports(
        self,
    ):
        member = MemberFactory.create()
        for kind, amount in [
            (AssociationDepositTransaction.Type.IMPORT, 150),
            (AssociationDepositTransaction.Type.IMPORT_OUTSTANDING, 50),
        ]:
            AssociationDepositTransaction.objects.create(
                member=member,
                transaction_type=kind,
                amount=amount,
                valid_at=datetime.date(2026, 11, 5),
            )
        for amount, exported in [(25, False), (75, True)]:
            deposit = AssociationDepositTransaction.objects.create(
                member=member,
                transaction_type=AssociationDepositTransaction.Type.IMPORT_OUTSTANDING,
                amount=amount,
                valid_at=datetime.date(2026, 11, 5),
            )
            kwargs = {} if exported else {"transaction": None}
            PaymentFactory.create(
                association_deposit_transaction=deposit,
                mandate_ref__member=member,
                amount=amount,
                type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT,
                **kwargs
            )
        AssociationDepositTransaction.objects.create(
            member=MemberFactory.create(),
            transaction_type=AssociationDepositTransaction.Type.IMPORT_OUTSTANDING,
            amount=999,
            valid_at=datetime.date(2026, 11, 5),
        )

        self.assertEqual(
            50,
            AssociationDepositCollectionService.get_collectable_amount(member=member),
        )
