import csv
import io

from django.core.files.uploadedfile import SimpleUploadedFile

from tapir.accounts.models import TapirUser
from tapir.bakery.models import PreferredBread
from tapir.bakery.tests.factories import BreadFactory
from tapir.associations.models import AssociationMembershipCreatedLogEntry
from tapir.associations.tests.factories import AssociationMembershipTypeFactory
from tapir.log.models import LogEntry
from tapir.utils.models import MemberImportedLogEntry
from tapir.utils.services.member_csv_upload_service import MemberCsvUploadService
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestRun(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.admin = TapirUser.objects.create(
            username="import-admin", email="admin@example.test"
        )

    def _upload(self, rows: str = "101;mika@example.test\n") -> SimpleUploadedFile:
        return SimpleUploadedFile("members.csv", ("Nr;Mailadresse\n" + rows).encode())

    def test_run_preview_savesNoMembersOrLogs(self):
        result = MemberCsvUploadService.run(
            dry_run=True, file=self._upload(), actor=self.admin
        )

        self.assertTrue(result.can_apply)
        self.assertFalse(Member.objects.exists())
        self.assertFalse(LogEntry.objects.exists())
        self.mock_keycloak_client.create_user.assert_not_called()
        self.mock_keycloak_client.update_user.assert_not_called()

    def test_run_whitespaceOnlyRows_ignoresEmptyRows(self):
        result = MemberCsvUploadService.run(
            file=self._upload("  ;  \n101;mika@example.test\n"),
            dry_run=True,
            actor=self.admin,
        )

        self.assertTrue(result.can_apply)
        self.assertEqual([3], [row.line for row in result.rows])

    def test_run_prefixedMemberNumbers_createsNewAndSkipsExisting(self):
        self._set_parameter(key=ParameterKeys.MEMBER_NUMBER_PREFIX, value="GKK")
        existing_member = MemberFactory.create(
            member_no=102, email="existing@example.test"
        )
        preview = MemberCsvUploadService.run(
            dry_run=True,
            file=self._upload(
                "GKK101;mika@example.test\nGKK102;changed@example.test\n"
            ),
            actor=self.admin,
        )
        self.assertTrue(preview.can_apply)
        self.assertFalse(Member.objects.filter(member_no=101).exists())

        result = MemberCsvUploadService.run(
            file=self._upload(
                "GKK101;mika@example.test\nGKK102;changed@example.test\n"
            ),
            dry_run=False,
            actor=self.admin,
        )

        self.assertTrue(result.applied)
        self.assertTrue(Member.objects.filter(member_no=101).exists())
        existing_member.refresh_from_db()
        self.assertEqual("existing@example.test", existing_member.email)
        self.assertEqual("Bereits vorhanden – übersprungen", result.rows[1].status)

    def test_run_repeatedFile_skipsPreviouslyImportedMember(self):
        MemberCsvUploadService.run(file=self._upload(), dry_run=False, actor=self.admin)
        log_count = LogEntry.objects.count()

        result = MemberCsvUploadService.run(
            file=self._upload(), dry_run=False, actor=self.admin
        )

        self.assertTrue(result.applied)
        self.assertEqual("Bereits vorhanden – übersprungen", result.rows[0].status)
        self.assertEqual(1, Member.objects.count())
        self.assertEqual(log_count, LogEntry.objects.count())

    def test_run_newAssociationMember_recordsAdminAsLogActor(self):
        membership_type = AssociationMembershipTypeFactory.create(name="Standard")
        file = SimpleUploadedFile(
            "members.csv",
            (
                "Nr;Mailadresse;Vereinsmitgliedschafttyp;Vereinsmitgliedschaft Start_Date\n"
                f"101;mika@example.test;{membership_type.name};01.03.2024\n"
            ).encode(),
        )
        preview = MemberCsvUploadService.run(dry_run=True, file=file, actor=self.admin)
        self.assertTrue(preview.can_apply)
        self.assertFalse(LogEntry.objects.exists())

        file.seek(0)
        result = MemberCsvUploadService.run(file=file, dry_run=False, actor=self.admin)

        self.assertTrue(result.applied)
        member = Member.objects.get(member_no=101)
        self.assertEqual(
            self.admin, MemberImportedLogEntry.objects.get(user=member).actor
        )
        self.assertEqual(
            self.admin,
            AssociationMembershipCreatedLogEntry.objects.get(user=member).actor,
        )
        self.assertFalse(
            LogEntry.objects.filter(user=member).exclude(actor=self.admin).exists()
        )

    def test_run_invalidRow_rollsBackWholeFile(self):
        result = MemberCsvUploadService.run(
            file=self._upload("101;mika@example.test\ninvalid;other@example.test\n"),
            dry_run=False,
            actor=self.admin,
        )

        self.assertFalse(result.applied)
        self.assertEqual(3, result.rows[1].line)
        self.assertEqual("Invalid member number: 'invalid'", result.rows[1].error)
        self.assertFalse(Member.objects.exists())
        self.assertFalse(LogEntry.objects.exists())

    def test_run_repeatedFile_preservesExistingMember(self):
        member = MemberFactory.create(member_no=101, email="original@example.test")
        historical_log = MemberImportedLogEntry().populate(
            model=member, user=member, actor=None
        )
        historical_log.save()
        result = MemberCsvUploadService.run(
            dry_run=True, file=self._upload(), actor=self.admin
        )
        self.assertIn("übersprungen", result.rows[0].status)

        MemberCsvUploadService.run(file=self._upload(), dry_run=False, actor=self.admin)

        member.refresh_from_db()
        self.assertEqual("original@example.test", member.email)
        historical_log.refresh_from_db()
        self.assertIsNone(historical_log.actor)
        self.assertEqual(1, Member.objects.count())
        self.mock_keycloak_client.update_user.assert_not_called()

    def test_run_existingAccountWithoutMembership_rollsBackFileWithoutExternalChanges(
        self,
    ):
        user = TapirUser.objects.create(
            email="MIKA@EXAMPLE.TEST", username="mika", keycloak_id="existing-account"
        )
        log_count = LogEntry.objects.count()
        result = MemberCsvUploadService.run(
            file=self._upload("101;another@example.test\n102;mika@example.test\n"),
            dry_run=False,
            actor=self.admin,
        )

        self.assertFalse(result.applied)
        self.assertIn("Benutzerkonto ohne Mitgliedschaft", result.rows[1].error)
        self.assertFalse(Member.objects.exists())
        self.assertEqual(log_count, LogEntry.objects.count())
        user.refresh_from_db()
        self.assertEqual("MIKA@EXAMPLE.TEST", user.email)
        self.mock_keycloak_client.create_user.assert_not_called()
        self.mock_keycloak_client.update_user.assert_not_called()

    def test_run_sharedEmailMatchingAccountWithoutMembership_rejectsImport(self):
        member = MemberFactory.create(member_no=100, email="mika@example.test")
        TapirUser.objects.create(
            email="MIKA+1@EXAMPLE.TEST",
            username="mika-other",
            keycloak_id="existing-account",
        )
        result = MemberCsvUploadService.run(
            file=self._upload(), dry_run=False, actor=self.admin
        )

        self.assertFalse(result.applied)
        self.assertIn("Benutzerkonto ohne Mitgliedschaft", result.rows[0].error)
        self.assertEqual(1, Member.objects.count())
        self.mock_keycloak_client.update_user.assert_not_called()

    def test_run_unknownColumn_rejectsBeforeWriting(self):
        result = MemberCsvUploadService.run(
            file=SimpleUploadedFile(
                "members.csv", b"Nr;Mailadresse;Typo\n101;mika@example.test;value\n"
            ),
            dry_run=False,
            actor=self.admin,
        )

        self.assertFalse(result.can_apply)
        self.assertEqual("Unbekannte Spalten: Typo", result.errors[0])
        self.assertFalse(Member.objects.exists())

    def test_run_filledTemplate_importsDeliveryAddressAndBreadPreferences(self):
        bread = BreadFactory.create(name="Roggen")
        data = {
            "Nr": "101",
            "Mailadresse": "mika@example.test",
            "Lieferadresse Straße": "Feldweg 2",
            "Lieferadresse Adresszusatz": "Hinterhaus",
            "Lieferadresse PLZ": "12345",
            "Lieferadresse Ort": "Teststadt",
            "Alternativer Ablageort": "Auf der Terrasse",
            "Lieblingsbrote": bread.name,
        }
        output = io.StringIO(MemberCsvUploadService.build_template())
        headers = next(csv.reader(output, delimiter=";"))
        headers[0] = headers[0].removeprefix("\ufeff")
        output.seek(0, io.SEEK_END)
        csv.writer(output, delimiter=";").writerow(
            data.get(header, "") for header in headers
        )
        preview = MemberCsvUploadService.run(
            dry_run=True,
            file=SimpleUploadedFile("members.csv", output.getvalue().encode()),
            actor=self.admin,
        )
        self.assertTrue(preview.can_apply, preview)
        self.assertFalse(Member.objects.exists())

        result = MemberCsvUploadService.run(
            file=SimpleUploadedFile("members.csv", output.getvalue().encode()),
            dry_run=False,
            actor=self.admin,
        )

        self.assertTrue(result.applied, result)
        member = Member.objects.get(member_no=101)
        self.assertFalse(member.delivery_same_as_billing_address)
        self.assertEqual("Feldweg 2", member.delivery_street)
        self.assertEqual("Hinterhaus", member.delivery_street_2)
        self.assertEqual("12345", member.delivery_postcode)
        self.assertEqual("Teststadt", member.delivery_city)
        self.assertEqual("Auf der Terrasse", member.delivery_drop_off_location)
        self.assertEqual(
            [bread], list(PreferredBread.objects.get(member=member).breads.all())
        )

    def test_run_missingEmailColumn_assignsPlaceholderEmail(self):
        preview = MemberCsvUploadService.run(
            dry_run=True,
            file=SimpleUploadedFile("members.csv", b"Nr\n101\n"),
            actor=self.admin,
        )
        self.assertTrue(preview.can_apply, preview)

        result = MemberCsvUploadService.run(
            file=SimpleUploadedFile("members.csv", b"Nr\n101\n"),
            dry_run=False,
            actor=self.admin,
        )

        self.assertTrue(result.applied, result)
        self.assertIn("+missing_mail_101@", Member.objects.get(member_no=101).email)

    def test_run_accountWithoutMembershipCreatedAfterPreview_rejectsReuseWithoutChanges(
        self,
    ):
        preview = MemberCsvUploadService.run(
            dry_run=True, file=self._upload(), actor=self.admin
        )
        self.assertTrue(preview.can_apply)
        user = TapirUser.objects.create(
            email="mika@example.test", username="mika", keycloak_id="existing-account"
        )
        log_count = LogEntry.objects.count()

        result = MemberCsvUploadService.run(
            file=self._upload(), dry_run=False, actor=self.admin
        )

        self.assertFalse(result.applied)
        self.assertIn("Benutzerkonto ohne Mitgliedschaft", result.rows[0].error)
        self.assertFalse(Member.objects.exists())
        self.assertEqual(log_count, LogEntry.objects.count())
        user.refresh_from_db()
        self.assertEqual("existing-account", user.keycloak_id)
        self.mock_keycloak_client.update_user.assert_not_called()
