import base64

from django.http import HttpResponse
from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.models import MailingListTemplate
from tapir.core.services.mailman.mailman_template_credentials_provider import (
    MailmanTemplateCredentialsProvider,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(MAILING_LIST_DOMAIN="example.com")
class TestMailmanTemplateView(TapirIntegrationTest):
    def _get(
        self, list_id: str, template_name: str, authorization: str | None
    ) -> HttpResponse:
        url = reverse(
            "core:mailman_template",
            kwargs={
                "version": "v1",
                "list_id": list_id,
                "template_name": template_name,
            },
        )
        headers = {} if authorization is None else {"Authorization": authorization}
        return self.client.get(url, headers=headers)

    @staticmethod
    def _build_valid_authorization() -> str:
        credentials = MailmanTemplateCredentialsProvider.get_credentials()
        encoded = base64.b64encode(
            f"{credentials.username}:{credentials.password}".encode()
        ).decode()
        return f"Basic {encoded}"

    def test_get_listOverrideExists_returnsListOverride(self):
        MailingListTemplate.objects.create(
            template_name=MailmanTemplateName.WELCOME, list_id=None, text="instance"
        )
        MailingListTemplate.objects.create(
            template_name=MailmanTemplateName.WELCOME,
            list_id="test.example.com",
            text="list",
        )

        response = self._get(
            list_id="test.example.com",
            template_name=MailmanTemplateName.WELCOME,
            authorization=self._build_valid_authorization(),
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )
        self.assertEqual("text/plain; charset=utf-8", response["Content-Type"])
        self.assertEqual("list", response.content.decode())

    def test_get_onlyInstanceOverrideExists_returnsInstanceOverride(self):
        MailingListTemplate.objects.create(
            template_name=MailmanTemplateName.WELCOME, list_id=None, text="instance"
        )

        response = self._get(
            list_id="test.example.com",
            template_name=MailmanTemplateName.WELCOME,
            authorization=self._build_valid_authorization(),
        )

        self.assertEqual("instance", response.content.decode())

    def test_get_noOverride_returnsCodeDefault(self):
        response = self._get(
            list_id="test.example.com",
            template_name=MailmanTemplateName.WELCOME,
            authorization=self._build_valid_authorization(),
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )
        self.assertTrue(
            response.content.decode().startswith(
                'Willkommen auf der Mailingliste "${display_name}"!'
            )
        )

    def test_get_unknownTemplateName_returns404(self):
        response = self._get(
            list_id="test.example.com",
            template_name="list:user:notice:probe",
            authorization=self._build_valid_authorization(),
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_404_NOT_FOUND
        )

    def test_get_missingCredentials_returns401(self):
        response = self._get(
            list_id="test.example.com",
            template_name=MailmanTemplateName.WELCOME,
            authorization=None,
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_401_UNAUTHORIZED
        )
        self.assertEqual(
            'Basic realm="mailman_templates"', response["WWW-Authenticate"]
        )

    def test_get_wrongCredentials_returns401(self):
        encoded = base64.b64encode(b"example.com:wrong").decode()

        response = self._get(
            list_id="test.example.com",
            template_name=MailmanTemplateName.WELCOME,
            authorization=f"Basic {encoded}",
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_401_UNAUTHORIZED
        )
