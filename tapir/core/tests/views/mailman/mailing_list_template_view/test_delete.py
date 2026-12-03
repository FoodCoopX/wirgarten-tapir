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
class TestDelete(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        MailmanTestHelper.mock_domain(
            test=self, mailing_list_datas=[MockMailingListData(name="list_a")]
        )
        for list_id in [None, "list_a.example.com"]:
            MailingListTemplate.objects.create(
                template_name=MailmanTemplateName.WELCOME, list_id=list_id, text="t"
            )

    def _delete(self, template_name: str, list_name: str | None):
        url = f"{reverse('core:mailing_list_template')}?template_name={template_name}"
        if list_name is not None:
            url = f"{url}&list_name={list_name}"
        return self.client.delete(url)

    def _get_remaining_list_ids(self) -> set[str | None]:
        return set(MailingListTemplate.objects.values_list("list_id", flat=True))

    def test_delete_loggedInAsNormalMember_returns403(
        self, mock_ensure_registered: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self._delete(
            template_name=MailmanTemplateName.WELCOME, list_name=None
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_403_FORBIDDEN
        )
        self.assertEqual({None, "list_a.example.com"}, self._get_remaining_list_ids())
        mock_ensure_registered.assert_not_called()

    def test_delete_withoutListName_deletesOnlyInstanceOverrideAndRegisters(
        self, mock_ensure_registered: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._delete(
            template_name=MailmanTemplateName.WELCOME, list_name=None
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )
        self.assertEqual({"list_a.example.com"}, self._get_remaining_list_ids())
        mock_ensure_registered.assert_called_once()

    def test_delete_withListName_deletesOnlyListOverride(self, _: MagicMock):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._delete(
            template_name=MailmanTemplateName.WELCOME, list_name="list_a@example.com"
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )
        self.assertEqual({None}, self._get_remaining_list_ids())
        entries = {entry["template_name"]: entry for entry in response.json()}
        self.assertIsNone(entries[MailmanTemplateName.WELCOME]["list_text"])

    def test_delete_unknownTemplateName_returns400(
        self, mock_ensure_registered: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self._delete(template_name="list:user:notice:probe", list_name=None)

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(
            ["Unbekannte Vorlage: list:user:notice:probe"], response.json()
        )
        self.assertEqual({None, "list_a.example.com"}, self._get_remaining_list_ids())
        mock_ensure_registered.assert_not_called()

    def test_delete_registrationFails_rollsBackTheDeletion(
        self, mock_ensure_registered: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        mock_ensure_registered.side_effect = MailmanConnectionError("test error")

        with self.assertRaises(MailmanConnectionError):
            self._delete(template_name=MailmanTemplateName.WELCOME, list_name=None)

        self.assertEqual({None, "list_a.example.com"}, self._get_remaining_list_ids())
