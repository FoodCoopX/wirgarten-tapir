import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from tapir.associations.models import AssociationDepositTransaction
from tapir.associations.services.association_deposit_collection_service import (
    AssociationDepositCollectionService,
)
from tapir.associations.services.association_deposit_member_service import (
    AssociationDepositMemberService,
)
from tapir.log.models import TextLogEntry
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestCreatePayments(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(2026, 11, 5, 12))
        self.member = MemberFactory.create()
        self.admin = MemberFactory.create(is_superuser=True)
        self.outstanding = AssociationDepositTransaction.objects.create(
            member=self.member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT_OUTSTANDING,
            amount=50,
            valid_at=datetime.date(2026, 11, 5),
        )
        AssociationDepositTransaction.objects.create(
            member=self.member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT,
            amount=150,
            valid_at=datetime.date(2026, 11, 5),
        )

    def test_createPayments_unpaidImport_schedulesOnceWithoutChangingBalance(self):
        payments = AssociationDepositCollectionService.create_payments(
            member=self.member, actor=self.admin, cache={}
        )

        self.assertEqual(1, len(payments))
        self.assertEqual(
            self.outstanding.pk, payments[0].association_deposit_transaction_id
        )
        self.assertEqual(Decimal("50"), payments[0].amount)
        self.assertEqual(
            Decimal("200"),
            AssociationDepositMemberService.get_amount(member=self.member),
        )
        entry = TextLogEntry.objects.get()
        self.assertEqual(self.member.pk, entry.user_id)
        self.assertEqual(self.admin.pk, entry.actor_id)
        self.assertEqual(
            [],
            AssociationDepositCollectionService.create_payments(
                member=self.member, actor=self.admin, cache={}
            ),
        )
        self.assertEqual(1, Payment.objects.count())
        self.assertEqual(1, TextLogEntry.objects.count())

    @patch.object(TextLogEntry, "save", autospec=True)
    def test_createPayments_logFailure_rollsBackPayment(self, mock_save: MagicMock):
        mock_save.side_effect = RuntimeError("log failed")

        with self.assertRaisesMessage(RuntimeError, "log failed"):
            AssociationDepositCollectionService.create_payments(
                member=self.member, actor=self.admin, cache={}
            )

        self.assertFalse(Payment.objects.exists())
        self.assertEqual(
            Decimal("200"),
            AssociationDepositMemberService.get_amount(member=self.member),
        )
