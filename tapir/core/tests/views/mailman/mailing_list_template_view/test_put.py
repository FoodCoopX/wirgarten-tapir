from unittest.mock import MagicMock, patch

from django.test import override_settings
from django.urls import reverse
from mailmanclient import MailmanConnectionError
from rest_framework import status

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.models import MailingListTemplate
from tapir.core.services.mailman.mailman_template_registrar import (
    MailmanTemplateRegistrar,
)
from tapir.core.tests.mailman_test_helper import MailmanTestHelper, MockMailingListData
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(MAILING_LISTS_ENABLED=True, MAILING_LIST_DOMAIN="example.com")
@patch.object(MailmanTemplateRegistrar, "ensure_registered", autospec=True)
class TestPut(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        MailmanTestHelper.mock_domain(
            test=self, mailing_list_datas=[MockMailingListData(name="list_a")]
        )

    def _put(self, data: dict):
        return self.client.put(
            reverse("core:mailing_list_template"),
            data=data,
            content_type="application/json",
        )

    def test_put_loggedInAsNormalMember_returns403(
        self, mock_ensure_registered: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self._put(
            {"template_name": MailmanTemplateName.WELCOME, "text": "text"}
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_403_FORBIDDEN
        )
        self.assertFalse(MailingListTemplate.objects.exists())
        mock_ensure_registered.assert_not_called()

    def test_put_withoutListName_savesInstanceOverrideAndRegisters(
        self, mock_ensure_registered: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._put(
            {"template_name": MailmanTemplateName.WELCOME, "text": " new text\n"}
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )
        template = MailingListTemplate.objects.get()
        self.assertEqual(MailmanTemplateName.WELCOME, template.template_name)
        self.assertIsNone(template.list_id)
        self.assertEqual(" new text\n", template.text)
        mock_ensure_registered.assert_called_once()
        entries = {entry["template_name"]: entry for entry in response.json()}
        self.assertEqual(
            " new text\n", entries[MailmanTemplateName.WELCOME]["instance_text"]
        )

    def test_put_withListName_savesListOverride(self, _: MagicMock):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._put(
            {
                "template_name": MailmanTemplateName.WELCOME,
                "list_name": "list_a@example.com",
                "text": "",
            }
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )
        template = MailingListTemplate.objects.get()
        self.assertEqual("list_a.example.com", template.list_id)
        self.assertEqual("", template.text)
        entries = {entry["template_name"]: entry for entry in response.json()}
        self.assertEqual("", entries[MailmanTemplateName.WELCOME]["list_text"])

    def test_put_overrideExists_updatesIt(self, _: MagicMock):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        MailingListTemplate.objects.create(
            template_name=MailmanTemplateName.WELCOME, list_id=None, text="old"
        )

        self._put({"template_name": MailmanTemplateName.WELCOME, "text": "new"})

        self.assertEqual("new", MailingListTemplate.objects.get().text)

    def test_put_registrationFails_rollsBackTheSave(
        self, mock_ensure_registered: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        MailingListTemplate.objects.create(
            template_name=MailmanTemplateName.WELCOME, list_id=None, text="old"
        )
        mock_ensure_registered.side_effect = MailmanConnectionError("test error")

        with self.assertRaises(MailmanConnectionError):
            self._put({"template_name": MailmanTemplateName.WELCOME, "text": "new"})

        self.assertEqual("old", MailingListTemplate.objects.get().text)

    def test_put_unknownTemplateName_returns400(
        self, mock_ensure_registered: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._put(
            {"template_name": "list:user:notice:probe", "text": "text"}
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(
            ["Unbekannte Vorlage: list:user:notice:probe"], response.json()
        )
        self.assertFalse(MailingListTemplate.objects.exists())
        mock_ensure_registered.assert_not_called()

    def test_put_unknownList_returns404(self, mock_ensure_registered: MagicMock):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._put(
            {
                "template_name": MailmanTemplateName.WELCOME,
                "list_name": "unknown@example.com",
                "text": "text",
            }
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_404_NOT_FOUND
        )
        self.assertFalse(MailingListTemplate.objects.exists())
        mock_ensure_registered.assert_not_called()
