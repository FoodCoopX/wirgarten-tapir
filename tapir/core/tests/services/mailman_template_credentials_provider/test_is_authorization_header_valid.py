import base64

from django.test import override_settings

from tapir.core.services.mailman.mailman_template_credentials_provider import (
    MailmanTemplateCredentialsProvider,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@override_settings(MAILING_LIST_DOMAIN="lists.example.com")
class TestIsAuthorizationHeaderValid(TapirUnitTest):
    @staticmethod
    def _build_header(username: str, password: str) -> str:
        encoded = base64.b64encode(f"{username}:{password}".encode()).decode()
        return f"Basic {encoded}"

    def test_isAuthorizationHeaderValid_correctCredentials_returnsTrue(self):
        credentials = MailmanTemplateCredentialsProvider.get_credentials()

        self.assertTrue(
            MailmanTemplateCredentialsProvider.is_authorization_header_valid(
                authorization_header=self._build_header(
                    username=credentials.username, password=credentials.password
                )
            )
        )

    def test_isAuthorizationHeaderValid_wrongPassword_returnsFalse(self):
        self.assertFalse(
            MailmanTemplateCredentialsProvider.is_authorization_header_valid(
                authorization_header=self._build_header(
                    username="lists.example.com", password="wrong"
                )
            )
        )

    def test_isAuthorizationHeaderValid_wrongUsername_returnsFalse(self):
        credentials = MailmanTemplateCredentialsProvider.get_credentials()

        self.assertFalse(
            MailmanTemplateCredentialsProvider.is_authorization_header_valid(
                authorization_header=self._build_header(
                    username="other.example.com", password=credentials.password
                )
            )
        )

    def test_isAuthorizationHeaderValid_malformedHeaders_returnsFalse(self):
        for header in [None, "", "Bearer token", "Basic not-base64!", "Basic //79"]:
            with self.subTest(header=header):
                self.assertFalse(
                    MailmanTemplateCredentialsProvider.is_authorization_header_valid(
                        authorization_header=header
                    )
                )
