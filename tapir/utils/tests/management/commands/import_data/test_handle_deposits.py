import datetime
from decimal import Decimal
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command

from tapir.associations.models import (
    AssociationDepositTransaction,
    AssociationMembership,
)
from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.log.models import TextLogEntry
from tapir.payments.config import PAYMENT_TYPE_ASSOCIATION_DEPOSIT
from tapir.utils.exceptions import TapirDataImportException
from tapir.wirgarten.models import ExportedFile, Member, Payment, PaymentTransaction
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestHandleDeposits(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(2026, 11, 5, 12))
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self.membership = AssociationMembershipFactory.create(
            start_date=datetime.date(2025, 1, 1)
        )

    def _run_import(self, arguments: list[str], csv_content: str) -> str:
        with TemporaryDirectory() as directory:
            path = Path(directory, "deposits.csv")
            path.write_text(csv_content)
            output = StringIO()
            call_command(
                "import-data",
                "--type",
                "deposits",
                "--file",
                str(path),
                *arguments,
                stdout=output,
            )
        return output.getvalue()

    def _prepare_reset(self) -> tuple[AssociationMembership, Payment]:
        for amount, pending in ((200, False), (50, True)):
            deposit = AssociationDepositTransaction.objects.create(
                member=self.membership.member,
                transaction_type=AssociationDepositTransaction.Type.SUBSCRIPTION,
                amount=amount,
                valid_at=datetime.date(2026, 11, 5),
            )
            if pending:
                PaymentFactory.create(
                    association_deposit_transaction=deposit,
                    mandate_ref__member=self.membership.member,
                    type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT,
                    amount=amount,
                    transaction=None,
                )
            else:
                PaymentFactory.create(
                    association_deposit_transaction=deposit,
                    mandate_ref__member=self.membership.member,
                    type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT,
                    amount=amount,
                    transaction__type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT,
                )
        requested = AssociationMembershipFactory.create(
            deposit_agreement_requested_at=datetime.datetime(
                2026, 11, 1, tzinfo=datetime.UTC
            )
        )
        other = PaymentFactory.create(type="Gemüse", transaction__type="Verträge")
        return requested, other

    def test_handle_dryRun_rollsBackImportedBalanceAndLogs(self):
        output = self._run_import(
            arguments=["--dry-run"],
            csv_content=f"Nr;Einlage Erhalten;\n{self.membership.member.member_no};200,00;\n;\n",
        )

        self.assertFalse(AssociationDepositTransaction.objects.exists())
        self.assertFalse(TextLogEntry.objects.exists())
        self.assertIn("Created: 1, Updated: 0, Skipped: 0", output)

    def test_handle_deleteAll_replacesOnlyDepositDataWithoutResetLog(self):
        requested, other = self._prepare_reset()
        deposit_transaction = PaymentTransaction.objects.get(
            type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT
        )

        self._run_import(
            arguments=["--delete-all"],
            csv_content=f"Nr;Einlage Erhalten\n{self.membership.member.member_no};150,00\n",
        )

        self.assertEqual(
            [Decimal("150")],
            list(
                AssociationDepositTransaction.objects.values_list("amount", flat=True)
            ),
        )
        self.assertFalse(
            Payment.objects.filter(type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT).exists()
        )
        self.assertFalse(
            PaymentTransaction.objects.filter(
                type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT
            ).exists()
        )
        self.assertTrue(
            Payment.objects.filter(
                id=other.id, transaction_id=other.transaction_id
            ).exists()
        )
        self.assertFalse(
            ExportedFile.objects.filter(
                id__in=[
                    deposit_transaction.csv_file_id,
                    deposit_transaction.xml_file_id,
                ]
            ).exists()
        )
        self.assertEqual(
            2,
            ExportedFile.objects.filter(
                id__in=[other.transaction.csv_file_id, other.transaction.xml_file_id]
            ).count(),
        )
        requested.refresh_from_db()
        self.assertIsNone(requested.deposit_agreement_requested_at)
        self.assertTrue(Member.objects.filter(id=self.membership.member_id).exists())
        self.assertTrue(
            AssociationMembership.objects.filter(id=self.membership.id).exists()
        )
        self.assertFalse(
            TextLogEntry.objects.filter(
                text="Vereinseinlagen beim Import zurückgesetzt."
            ).exists()
        )

    def test_handle_deleteAllDryRun_preservesDepositData(self):
        requested, _ = self._prepare_reset()
        transaction_ids = list(
            AssociationDepositTransaction.objects.values_list("id", flat=True)
        )
        payment_ids = list(Payment.objects.values_list("id", flat=True))

        self._run_import(
            arguments=["--delete-all", "--dry-run"],
            csv_content=f"Nr;Einlage Erhalten\n{self.membership.member.member_no};150,00\n",
        )

        self.assertCountEqual(
            transaction_ids,
            AssociationDepositTransaction.objects.values_list("id", flat=True),
        )
        self.assertCountEqual(payment_ids, Payment.objects.values_list("id", flat=True))
        requested.refresh_from_db()
        self.assertIsNotNone(requested.deposit_agreement_requested_at)

    def test_handle_unsupportedUpdate_rejectsBeforeDeletingData(self):
        requested, _ = self._prepare_reset()
        transaction_ids = list(
            AssociationDepositTransaction.objects.values_list("id", flat=True)
        )
        payment_ids = list(Payment.objects.values_list("id", flat=True))

        with self.assertRaisesMessage(
            TapirDataImportException,
            "Der Einlagenimport unterstützt --update yes nicht. Er ist nur für die Erstübernahme vorgesehen.",
        ):
            self._run_import(
                arguments=["--update", "yes", "--delete-all"],
                csv_content=f"Nr;Einlage Erhalten\n{self.membership.member.member_no};150,00\n",
            )

        self.assertCountEqual(
            transaction_ids,
            AssociationDepositTransaction.objects.values_list("id", flat=True),
        )
        self.assertCountEqual(payment_ids, Payment.objects.values_list("id", flat=True))
        requested.refresh_from_db()
        self.assertIsNotNone(requested.deposit_agreement_requested_at)
