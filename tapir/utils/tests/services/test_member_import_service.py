import csv
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from tapir.accounts.models import TapirUser
from tapir.bakery.models import PreferredBread
from tapir.bakery.tests.factories import BreadFactory
from tapir.associations.models import AssociationMembershipCreatedLogEntry
from tapir.associations.tests.factories import AssociationMembershipTypeFactory
from tapir.log.models import LogEntry
from tapir.utils.exceptions import TapirDataImportException
from tapir.utils.models import MemberImportedLogEntry
from tapir.utils.services.member_import_service import MemberImportService
from tapir.utils.services.csv_file_reader import CsvData
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class TestMemberImportService(TapirIntegrationTest):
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

    def test_preview_validMember_rollsBackWrites(self):
        token, result = MemberImportService.preview(
            file=self._upload(), user_id=self.admin.id
        )

        self.assertTrue(result.can_apply)
        self.assertIsNotNone(token)
        self.assertFalse(Member.objects.exists())
        self.assertFalse(LogEntry.objects.exists())
        self.mock_keycloak_client.create_user.assert_not_called()
        self.mock_keycloak_client.update_user.assert_not_called()

    def test_apply_prefixedMemberNumbers_createsNewAndSkipsExisting(self):
        self._set_parameter(key=ParameterKeys.MEMBER_NUMBER_PREFIX, value="GKK")
        existing_member = MemberFactory.create(
            member_no=102, email="existing@example.test"
        )
        token, preview = MemberImportService.preview(
            file=self._upload(
                "GKK101;mika@example.test\nGKK102;changed@example.test\n"
            ),
            user_id=self.admin.id,
        )
        self.assertTrue(preview.can_apply)
        self.assertFalse(Member.objects.filter(member_no=101).exists())

        result = MemberImportService.apply(user_id=self.admin.id, token=token)

        self.assertTrue(result.applied)
        self.assertTrue(Member.objects.filter(member_no=101).exists())
        existing_member.refresh_from_db()
        self.assertEqual("existing@example.test", existing_member.email)
        self.assertEqual("Bereits vorhanden – übersprungen", result.rows[1].status)

    def test_apply_validPreview_createsMemberOnce(self):
        token, _ = MemberImportService.preview(
            file=self._upload(), user_id=self.admin.id
        )

        result = MemberImportService.apply(user_id=self.admin.id, token=token)

        self.assertTrue(result.applied)
        with self.assertRaises(TapirDataImportException):
            MemberImportService.apply(user_id=self.admin.id, token=token)
        self.assertEqual(1, Member.objects.count())

    def test_apply_newAssociationMember_attributesImportLogsToAdmin(self):
        membership_type = AssociationMembershipTypeFactory.create(name="Standard")
        file = SimpleUploadedFile(
            "members.csv",
            (
                "Nr;Mailadresse;Vereinsmitgliedschafttyp;Vereinsmitgliedschaft Start_Date\n"
                f"101;mika@example.test;{membership_type.name};01.03.2024\n"
            ).encode(),
        )
        token, preview = MemberImportService.preview(file=file, user_id=self.admin.id)
        self.assertTrue(preview.can_apply)
        self.assertFalse(LogEntry.objects.exists())

        result = MemberImportService.apply(user_id=self.admin.id, token=token)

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
        data = CsvData(
            headers=["Nr", "Mailadresse"],
            rows=[
                {"Nr": "101", "Mailadresse": "mika@example.test"},
                {"Nr": "invalid", "Mailadresse": "other@example.test"},
            ],
        )

        result = MemberImportService.run(
            data=data, dry_run=False, actor_id=self.admin.id
        )

        self.assertFalse(result.applied)
        self.assertEqual(3, result.rows[1].line)
        self.assertTrue(result.rows[1].error)
        self.assertFalse(Member.objects.exists())
        self.assertFalse(LogEntry.objects.exists())

    def test_apply_repeatedFile_preservesExistingMember(self):
        member = MemberFactory.create(member_no=101, email="original@example.test")
        historical_log = MemberImportedLogEntry().populate(
            model=member, user=member, actor=None
        )
        historical_log.save()
        token, result = MemberImportService.preview(
            file=self._upload(), user_id=self.admin.id
        )
        self.assertIn("übersprungen", result.rows[0].status)

        MemberImportService.apply(user_id=self.admin.id, token=token)

        member.refresh_from_db()
        self.assertEqual("original@example.test", member.email)
        historical_log.refresh_from_db()
        self.assertIsNone(historical_log.actor)
        self.assertEqual(1, Member.objects.count())
        self.mock_keycloak_client.update_user.assert_not_called()

    def test_run_existingLogin_rollsBackFileWithoutExternalChanges(self):
        user = TapirUser.objects.create(
            email="MIKA@EXAMPLE.TEST", username="mika", keycloak_id="existing-account"
        )
        log_count = LogEntry.objects.count()
        data = CsvData(
            headers=["Nr", "Mailadresse"],
            rows=[
                {"Nr": "101", "Mailadresse": "another@example.test"},
                {"Nr": "102", "Mailadresse": "mika@example.test"},
            ],
        )

        result = MemberImportService.run(
            data=data, dry_run=False, actor_id=self.admin.id
        )

        self.assertFalse(result.applied)
        self.assertIn("Benutzerkonto ohne Mitgliedschaft", result.rows[1].error)
        self.assertFalse(Member.objects.exists())
        self.assertEqual(log_count, LogEntry.objects.count())
        user.refresh_from_db()
        self.assertEqual("MIKA@EXAMPLE.TEST", user.email)
        self.mock_keycloak_client.create_user.assert_not_called()
        self.mock_keycloak_client.update_user.assert_not_called()

    def test_run_sharedEmailWithExistingLogin_usesImporterResolvedAddress(self):
        member = MemberFactory.create(member_no=100, email="mika@example.test")
        TapirUser.objects.create(
            email="MIKA+1@EXAMPLE.TEST",
            username="mika-other",
            keycloak_id="existing-account",
        )
        data = CsvData(
            headers=["Nr", "Mailadresse"],
            rows=[
                {"Nr": "101", "Mailadresse": member.email},
            ],
        )

        result = MemberImportService.run(
            data=data, dry_run=False, actor_id=self.admin.id
        )

        self.assertFalse(result.applied)
        self.assertIn("Benutzerkonto ohne Mitgliedschaft", result.rows[0].error)
        self.assertEqual(1, Member.objects.count())
        self.mock_keycloak_client.update_user.assert_not_called()

    def test_run_unknownColumn_rejectsBeforeWriting(self):
        result = MemberImportService.run(
            data=CsvData(
                headers=["Nr", "Mailadresse", "Typo"],
                rows=[
                    {"Nr": "101", "Mailadresse": "mika@example.test", "Typo": "value"}
                ],
            ),
            dry_run=False,
            actor_id=self.admin.id,
        )

        self.assertFalse(result.can_apply)
        self.assertIn("Unbekannte Spalten", result.errors[0])
        self.assertFalse(Member.objects.exists())

    def test_apply_filledTemplate_importsExistingImporterFields(self):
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
        output = io.StringIO(MemberImportService.build_template())
        headers = next(csv.reader(output, delimiter=";"))
        headers[0] = headers[0].removeprefix("\ufeff")
        output.seek(0, io.SEEK_END)
        csv.writer(output, delimiter=";").writerow(
            data.get(header, "") for header in headers
        )
        token, preview = MemberImportService.preview(
            file=SimpleUploadedFile("members.csv", output.getvalue().encode()),
            user_id=self.admin.id,
        )
        self.assertTrue(preview.can_apply, preview)
        self.assertFalse(Member.objects.exists())

        result = MemberImportService.apply(user_id=self.admin.id, token=token)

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

    def test_apply_missingEmailColumn_usesImporterPlaceholder(self):
        token, preview = MemberImportService.preview(
            file=SimpleUploadedFile("members.csv", b"Nr\n101\n"),
            user_id=self.admin.id,
        )
        self.assertTrue(preview.can_apply, preview)

        result = MemberImportService.apply(user_id=self.admin.id, token=token)

        self.assertTrue(result.applied, result)
        self.assertIn("+missing_mail_101@", Member.objects.get(member_no=101).email)

    def test_apply_loginCreatedAfterPreview_rejectsReuseWithoutChanges(self):
        token, preview = MemberImportService.preview(
            file=self._upload(), user_id=self.admin.id
        )
        self.assertTrue(preview.can_apply)
        user = TapirUser.objects.create(
            email="mika@example.test", username="mika", keycloak_id="existing-account"
        )
        log_count = LogEntry.objects.count()

        result = MemberImportService.apply(user_id=self.admin.id, token=token)

        self.assertFalse(result.applied)
        self.assertIn("Benutzerkonto ohne Mitgliedschaft", result.rows[0].error)
        self.assertFalse(Member.objects.exists())
        self.assertEqual(log_count, LogEntry.objects.count())
        user.refresh_from_db()
        self.assertEqual("existing-account", user.keycloak_id)
        self.mock_keycloak_client.update_user.assert_not_called()
