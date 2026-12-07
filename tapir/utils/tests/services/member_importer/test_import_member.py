import io

from django.core.management.base import OutputWrapper

from tapir.accounts.models import TapirUser
from tapir.utils.services.member_importer import MemberImporter
from tapir.utils.models import MemberImportedLogEntry
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.models import Member
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestImportMember(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_importMember_existingAccount_addsMembershipToThatAccount(self):
        user = TapirUser.objects.create(email="mika@example.test", username="mika")

        MemberImporter.import_member(
            row={"Nr": "101", "Mailadresse": user.email},
            update_existing=False,
            dry_run=False,
            stdout=OutputWrapper(io.StringIO()),
        )

        member = Member.objects.get(member_no=101)
        self.assertEqual(user.id, member.id)
        self.assertIsNone(MemberImportedLogEntry.objects.get(user=member).actor)
