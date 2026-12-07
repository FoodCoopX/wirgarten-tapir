from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status

from tapir.wirgarten.models import Member
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestMemberImportPreviewView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_post_anonymous_returns401(self):
        self.assertStatusCode(
            self.client.post(reverse("utils:member_import_preview")),
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_post_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))
        self.assertStatusCode(
            self.client.post(reverse("utils:member_import_preview")),
            status.HTTP_403_FORBIDDEN,
        )

    def test_post_validFile_returnsPreviewWithoutSaving(self):
        self._login_as_admin()
        file = SimpleUploadedFile(
            "members.csv", b"Nr;Mailadresse\n101;mika@example.test\n"
        )
        response = self.client.post(
            reverse("utils:member_import_preview"), {"file": file}
        )
        self.assertStatusCode(response, status.HTTP_200_OK)
        data = response.json()
        self.assertTrue(data["can_apply"])
        self.assertFalse(Member.objects.filter(member_no=101).exists())

    def test_post_invalidMemberNumber_returnsRowErrorWithoutSaving(self):
        self._login_as_admin()
        member_count = Member.objects.count()
        file = SimpleUploadedFile(
            "members.csv",
            b"Nr;Mailadresse;Vorname;Nachname\ninvalid;mika@example.test;Mika;Beispiel\n",
        )
        response = self.client.post(
            reverse("utils:member_import_preview"), {"file": file}
        )
        self.assertStatusCode(response, status.HTTP_200_OK)
        data = response.json()
        self.assertFalse(data["can_apply"])
        self.assertEqual(2, data["rows"][0]["line"])
        self.assertEqual("Invalid member number: 'invalid'", data["rows"][0]["error"])
        self.assertEqual("invalid", data["rows"][0]["member_number"])
        self.assertEqual("Mika Beispiel", data["rows"][0]["full_name"])
        self.assertEqual(member_count, Member.objects.count())

    def test_post_unsupportedFile_returns400(self):
        self._login_as_admin()
        response = self.client.post(
            reverse("utils:member_import_preview"),
            {"file": SimpleUploadedFile("members.txt", b"data")},
        )
        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertIn("CSV-Datei", response.json()["detail"])
