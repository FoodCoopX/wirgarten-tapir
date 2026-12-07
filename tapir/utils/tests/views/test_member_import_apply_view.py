from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status

from tapir.utils.models import MemberImportedLogEntry
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestMemberImportApplyView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_post_anonymous_returns401(self):
        self.assertStatusCode(
            self.client.post(reverse("utils:member_import_apply")),
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_post_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))
        self.assertStatusCode(
            self.client.post(reverse("utils:member_import_apply")),
            status.HTTP_403_FORBIDDEN,
        )

    def test_post_validFile_importsMemberWithAdminLogActor(self):
        admin = self._login_as_admin()
        file = SimpleUploadedFile(
            "members.csv", b"Nr;Mailadresse\n101;mika@example.test\n"
        )
        response = self.client.post(
            reverse("utils:member_import_apply"), {"file": file}
        )
        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTrue(response.json()["applied"])
        member = Member.objects.get(member_no=101)
        self.assertEqual("mika@example.test", member.email)
        self.assertEqual(
            admin.id, MemberImportedLogEntry.objects.get(user=member).actor_id
        )

    def test_post_missingFile_returns400(self):
        self._login_as_admin()

        response = self.client.post(reverse("utils:member_import_apply"))

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", response.json())

    def test_post_invalidRow_doesNotImportAnyMember(self):
        self._login_as_admin()
        file = SimpleUploadedFile(
            "members.csv",
            b"Nr;Mailadresse\n101;mika@example.test\ninvalid;other@example.test\n",
        )

        response = self.client.post(
            reverse("utils:member_import_apply"), {"file": file}
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertFalse(response.json()["applied"])
        self.assertFalse(Member.objects.filter(member_no=101).exists())
