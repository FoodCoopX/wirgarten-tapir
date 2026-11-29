import csv
import datetime
from decimal import Decimal
from io import StringIO

from tapir.associations.models import (
    AssociationDepositTransaction,
    AssociationMembershipUpdatedLogEntry,
)
from tapir.associations.services.association_deposit_annotator import (
    AssociationDepositAnnotator,
)
from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.log.models import TextLogEntry
from tapir.utils.config import MEMBER_IMPORT_STATUS_CREATED
from tapir.utils.exceptions import TapirDataImportException
from tapir.utils.services.association_deposit_importer import AssociationDepositImporter
from tapir.wirgarten.models import Member, Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestImportDeposit(TapirIntegrationTest):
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
        self.row = {
            "Nr": str(self.membership.member.member_no),
            "Einlage Erhalten": "150,00",
            "Einlage Offen": "50,00",
        }

    def test_importDeposit_receivedAndOutstanding_preservesBalancesWithoutPayment(self):
        result = AssociationDepositImporter.import_deposit(row=self.row, cache={})

        self.assertEqual(MEMBER_IMPORT_STATUS_CREATED, result)
        totals = AssociationDepositAnnotator.annotate_members(
            Member.objects.filter(pk=self.membership.member_id)
        ).get()
        self.assertEqual(200, totals.deposit_agreed)
        self.assertEqual(150, totals.deposit_exported)
        self.assertCountEqual(
            [
                (AssociationDepositTransaction.Type.IMPORT, Decimal("150")),
                (AssociationDepositTransaction.Type.IMPORT_OUTSTANDING, Decimal("50")),
            ],
            AssociationDepositTransaction.objects.values_list(
                "transaction_type", "amount"
            ),
        )
        self.assertFalse(Payment.objects.exists())
        self.assertEqual(self.membership.member_id, TextLogEntry.objects.get().user_id)

    def test_importDeposit_individualAgreement_recordsRequestWithoutTransaction(self):
        row = {"Nr": self.row["Nr"], "Einlage Status": "offen"}

        AssociationDepositImporter.import_deposit(row=row, cache={})

        self.membership.refresh_from_db()
        self.assertIsNotNone(self.membership.deposit_agreement_requested_at)
        self.assertFalse(AssociationDepositTransaction.objects.exists())
        self.assertFalse(Payment.objects.exists())
        entry = AssociationMembershipUpdatedLogEntry.objects.get()
        self.assertEqual(self.membership.member_id, entry.user_id)
        self.assertIsNone(entry.actor_id)

    def test_importDeposit_repeatedAmounts_rejectsWithoutDuplicateTransactions(self):
        AssociationDepositImporter.import_deposit(row=self.row, cache={})
        transactions = list(
            AssociationDepositTransaction.objects.values_list("pk", flat=True)
        )

        with self.assertRaisesMessage(
            TapirDataImportException,
            "Für dieses Mitglied bestehen bereits Einlagenbuchungen oder eine offene Vereinbarung. "
            "Der Einlagenimport unterstützt nur die Erstübernahme.",
        ):
            AssociationDepositImporter.import_deposit(row=self.row, cache={})

        self.assertCountEqual(
            transactions,
            AssociationDepositTransaction.objects.values_list("pk", flat=True),
        )
        self.assertFalse(Payment.objects.exists())

    def test_importDeposit_resolvedAgreement_doesNotReopenRequest(self):
        AssociationDepositTransaction.objects.create(
            member=self.membership.member,
            transaction_type=AssociationDepositTransaction.Type.SUBSCRIPTION,
            amount=200,
            valid_at=datetime.date(2026, 11, 5),
        )

        with self.assertRaisesMessage(
            TapirDataImportException,
            "Für dieses Mitglied bestehen bereits Einlagenbuchungen oder eine offene Vereinbarung. "
            "Der Einlagenimport unterstützt nur die Erstübernahme.",
        ):
            AssociationDepositImporter.import_deposit(
                row={"Nr": self.row["Nr"], "Einlage Status": "offen"}, cache={}
            )

        self.membership.refresh_from_db()
        self.assertIsNone(self.membership.deposit_agreement_requested_at)
        self.assertFalse(AssociationMembershipUpdatedLogEntry.objects.exists())

    def test_importDeposit_existingRequest_doesNotReplaceAgreement(self):
        requested_at = datetime.datetime(2026, 11, 1, tzinfo=datetime.UTC)
        self.membership.deposit_agreement_requested_at = requested_at
        self.membership.save(update_fields=["deposit_agreement_requested_at"])

        with self.assertRaisesMessage(
            TapirDataImportException,
            "Für dieses Mitglied bestehen bereits Einlagenbuchungen oder eine offene Vereinbarung. "
            "Der Einlagenimport unterstützt nur die Erstübernahme.",
        ):
            AssociationDepositImporter.import_deposit(row=self.row, cache={})

        self.membership.refresh_from_db()
        self.assertEqual(requested_at, self.membership.deposit_agreement_requested_at)
        self.assertFalse(AssociationDepositTransaction.objects.exists())

    def test_importDeposit_prefixedMemberNumber_usesExistingParser(self):
        self._set_parameter(key=ParameterKeys.MEMBER_NUMBER_PREFIX, value="GKK")

        AssociationDepositImporter.import_deposit(
            row={**self.row, "Nr": f"GKK{self.row['Nr']}"}, cache={}
        )

        self.assertEqual(
            2,
            AssociationDepositTransaction.objects.filter(
                member=self.membership.member
            ).count(),
        )

    def test_importDeposit_endedMembership_preservesHistoricalBalance(self):
        self.membership.end_date = datetime.date(2026, 10, 31)
        self.membership.save(update_fields=["end_date"])

        AssociationDepositImporter.import_deposit(row=self.row, cache={})

        self.assertEqual(
            2,
            AssociationDepositTransaction.objects.filter(
                member=self.membership.member
            ).count(),
        )
        self.assertFalse(Payment.objects.exists())

    def test_importDeposit_unknownColumns_listsNames(self):
        with self.assertRaisesMessage(
            TapirDataImportException,
            "Unbekannte Spalten im Einlagenimport: Andere Spalte, Unbekannt.",
        ):
            AssociationDepositImporter.import_deposit(
                row={**self.row, "Unbekannt": "x", "Andere Spalte": "y"}, cache={}
            )

    def test_importDeposit_emptyTrailingColumns_ignoresThem(self):
        row = next(
            csv.DictReader(
                StringIO(f"Nr;Einlage Erhalten;\n{self.row['Nr']};200,00;;\n"),
                delimiter=";",
            )
        )

        AssociationDepositImporter.import_deposit(row=row, cache={})

        self.assertEqual(
            Decimal("200"), AssociationDepositTransaction.objects.get().amount
        )

    def test_importDeposit_extraCells_raisesClearImportError(self):
        row = next(
            csv.DictReader(
                StringIO(f"Nr;Einlage Erhalten\n{self.row['Nr']};200,00;zusätzlich\n"),
                delimiter=";",
            )
        )

        with self.assertRaisesMessage(
            TapirDataImportException, "Die Zeile enthält Daten ohne Spaltenüberschrift."
        ):
            AssociationDepositImporter.import_deposit(row=row, cache={})

        self.assertFalse(AssociationDepositTransaction.objects.exists())

    def test_importDeposit_invalidAmount_raisesImportError(self):
        with self.assertRaisesMessage(
            TapirDataImportException, "Ungültiger Betrag in Einlage Erhalten."
        ):
            AssociationDepositImporter.import_deposit(
                row={**self.row, "Einlage Erhalten": "ungültig"}, cache={}
            )

    def test_importDeposit_invalidStatus_raisesImportError(self):
        with self.assertRaisesMessage(
            TapirDataImportException, "Einlage Status muss vereinbart oder offen sein."
        ):
            AssociationDepositImporter.import_deposit(
                row={**self.row, "Einlage Status": "unbekannt"}, cache={}
            )

    def test_importDeposit_openAgreementWithAmount_raisesImportError(self):
        with self.assertRaisesMessage(
            TapirDataImportException,
            "Eine offene Vereinbarung darf keinen Einlagenbetrag enthalten.",
        ):
            AssociationDepositImporter.import_deposit(
                row={**self.row, "Einlage Status": "offen"}, cache={}
            )

    def test_importDeposit_missingMember_raisesImportError(self):
        with self.assertRaisesMessage(
            TapirDataImportException,
            "Kein Mitglied mit der Mitgliedsnummer 999999 gefunden.",
        ):
            AssociationDepositImporter.import_deposit(
                row={**self.row, "Nr": "999999"}, cache={}
            )

    def test_importDeposit_emptyRow_isIgnored(self):
        self.assertIsNone(
            AssociationDepositImporter.import_deposit(
                row={"Nr": "", "Einlage Erhalten": " "}, cache={}
            )
        )
