from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.models import MailingListTemplate
from tapir.core.tests.mailman_test_helper import MailmanTestHelper, MockMailingListData
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(MAILING_LISTS_ENABLED=True, MAILING_LIST_DOMAIN="example.com")
class TestMailingListTemplatesView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        MailmanTestHelper.mock_domain(
            test=self, mailing_list_datas=[MockMailingListData(name="list_a")]
        )
        MailingListTemplate.objects.create(
            template_name=MailmanTemplateName.WELCOME, list_id=None, text="instance"
        )
        MailingListTemplate.objects.create(
            template_name=MailmanTemplateName.WELCOME,
            list_id="list_a.example.com",
            text="list",
        )

    @staticmethod
    def _build_url(list_name: str | None) -> str:
        url = reverse("core:mailing_list_templates")
        return url if list_name is None else f"{url}?list_name={list_name}"

    def test_get_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(self._build_url(list_name=None))

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_403_FORBIDDEN
        )

    @override_settings(MAILING_LISTS_ENABLED=False)
    def test_get_mailingListsDisabled_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(self._build_url(list_name=None))

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_403_FORBIDDEN
        )

    def test_get_withoutListName_returnsInstanceLevel(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(self._build_url(list_name=None))

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )
        entries = {entry["template_name"]: entry for entry in response.json()}
        self.assertEqual(set(MailmanTemplateName), set(entries.keys()))
        welcome = entries[MailmanTemplateName.WELCOME]
        self.assertEqual("instance", welcome["instance_text"])
        self.assertIsNone(welcome["list_text"])
        self.assertTrue(
            welcome["default_text"].startswith(
                'Willkommen auf der Mailingliste "${display_name}"!'
            )
        )

    def test_get_withListName_returnsListLevel(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(self._build_url(list_name="list_a@example.com"))

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )
        entries = {entry["template_name"]: entry for entry in response.json()}
        self.assertEqual(
            "instance", entries[MailmanTemplateName.WELCOME]["instance_text"]
        )
        self.assertEqual("list", entries[MailmanTemplateName.WELCOME]["list_text"])
        self.assertIsNone(entries[MailmanTemplateName.GOODBYE]["list_text"])

    def test_get_unknownList_returns404(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(self._build_url(list_name="unknown@example.com"))

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_404_NOT_FOUND
        )
