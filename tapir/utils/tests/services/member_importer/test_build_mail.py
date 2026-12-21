from tapir.utils.services.member_importer import MemberImporter
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestBuildMail(TapirIntegrationTest):
    def test_buildMail_mailWithUppercase_returnsNormalisedMail(self):
        result = MemberImporter.build_mail(
            row={"Mailadresse": " Test.User@Example.org "}, member_no=12
        )

        self.assertEqual("test.user@example.org", result)

    def test_buildMail_otherMemberHasSameMailInDifferentCase_returnsMailWithSuffix(
        self,
    ):
        MemberFactory.create(member_no=11, email="test.user@example.org")

        result = MemberImporter.build_mail(
            row={"Mailadresse": "Test.User@Example.org"}, member_no=12
        )

        self.assertEqual("test.user+1@example.org", result)
