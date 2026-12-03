from django.test import override_settings

from tapir.core.services.mailman.mailman_template_credentials_provider import (
    MailmanTemplateCredentialsProvider,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestGetCredentials(TapirUnitTest):
    @override_settings(MAILING_LIST_DOMAIN="lists.example.com", SECRET_KEY="secret")
    def test_getCredentials_default_usernameIsTheDomainAndPasswordIsStable(self):
        credentials = MailmanTemplateCredentialsProvider.get_credentials()

        self.assertEqual("lists.example.com", credentials.username)
        self.assertEqual(
            credentials.password,
            MailmanTemplateCredentialsProvider.get_credentials().password,
        )

    def test_getCredentials_differentSecretKey_passwordChanges(self):
        with override_settings(SECRET_KEY="secret1"):
            password1 = MailmanTemplateCredentialsProvider.get_credentials().password
        with override_settings(SECRET_KEY="secret2"):
            password2 = MailmanTemplateCredentialsProvider.get_credentials().password

        self.assertNotEqual(password1, password2)
