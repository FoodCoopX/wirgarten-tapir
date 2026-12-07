from unittest.mock import patch, Mock, call, MagicMock

from django.http import Http404
from rest_framework.response import Response
from tapir.mail.models import EmailConfigurationVersion
from tapir.mail.services.bcc_copy import BccCopy
from tapir.mail.tests.factories import EmailConfigurationVersionFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest
from tapir.mail.views.email_configurations import EmailConfigurationVersionViewSet


class TestEmailConfigurationVersion(TapirUnitTest):
    @patch("tapir.mail.views.email_configurations.get_object_or_404")
    def test_sendTestEmail_emailConfigurationDoesntExist_throwsException(
        self, mock_get_object_or_404: Mock
    ):
        exception_class = Http404
        mock_get_object_or_404.side_effect = exception_class("TestException")
        email_configuration_version_id = 123
        with self.assertRaises(exception_class):
            EmailConfigurationVersionViewSet().send_test_email(
                None, email_configuration_version_id
            )

    def test_sendTestMail_invalidRecipient_returns400Response(self):
        for recipients in [
            [],  # no recipients
            [["test@test.de", 1]],  # invalid recipient
        ]:
            with self.subTest(recipients=recipients):
                mock_request = Mock()
                mock_request.data.get.return_value = recipients
                email_configuration_version_id = 123
                patcher = patch(
                    "tapir.mail.views.email_configurations.get_object_or_404"
                )
                mock_get_object_or_404 = patcher.start()
                self.addCleanup(patcher.stop)

                response = EmailConfigurationVersionViewSet().send_test_email(
                    mock_request, email_configuration_version_id
                )

                mock_get_object_or_404.assert_called_once_with(
                    EmailConfigurationVersion, id=email_configuration_version_id
                )
                mock_request.data.get.assert_called_once_with("recipients", [])
                self.assertIsInstance(response, Response)
                self.assertEqual(400, response.status_code)

    @patch(
        "tapir.mail.views.email_configurations.replace_tokens",
        autospec=True,
        side_effect=lambda mjml, *_, **__: mjml,
    )
    @patch(
        "tapir.mail.views.email_configurations.mjml2html",
        autospec=True,
        side_effect=lambda mjml: f"html of {mjml}",
    )
    @patch.object(BccCopy, "build", autospec=True, return_value=None)
    @patch("tapir.mail.views.email_configurations.build_email", autospec=True)
    @patch("tapir.mail.views.email_configurations.get_object_or_404", autospec=True)
    def test_sendTestMail_validRecipient_sendsMailAndReturns200Response(
        self,
        mock_get_object_or_404: MagicMock,
        mock_build_email: MagicMock,
        mock_build_bcc_copy: MagicMock,
        _: MagicMock,
        __: MagicMock,
    ):
        mock_request = Mock()
        recipients = ["test@test.de", "test2@mail.de"]
        mock_request.data.get.return_value = recipients
        email_configuration_version_id = 123
        email_configuration_version = self._build_email_configuration_version()
        mock_get_object_or_404.return_value = email_configuration_version

        response = EmailConfigurationVersionViewSet().send_test_email(
            mock_request, email_configuration_version_id
        )

        mock_get_object_or_404.assert_called_once_with(
            EmailConfigurationVersion, id=email_configuration_version_id
        )
        mock_request.data.get.assert_called_once_with("recipients", [])
        self.assertIsInstance(response, Response)
        self.assertEqual(200, response.status_code)
        html = f"html of {email_configuration_version.content}"
        self.assertEqual(2, mock_build_email.call_count)
        mock_build_email.assert_has_calls(
            [
                call(
                    html=html,
                    subject=email_configuration_version.subject,
                    recipients=["test@test.de"],
                ),
                call(
                    html=html,
                    subject=email_configuration_version.subject,
                    recipients=["test2@mail.de"],
                ),
            ],
            any_order=True,
        )
        self.assertEqual(2, mock_build_email.return_value.send.call_count)
        mock_build_bcc_copy.assert_called_with(
            original=mock_build_email.return_value, html=html, bcc_provider=None
        )

    @patch(
        "tapir.mail.views.email_configurations.replace_tokens",
        autospec=True,
        side_effect=lambda mjml, *_, **__: mjml,
    )
    @patch("tapir.mail.views.email_configurations.mjml2html", autospec=True)
    @patch.object(BccCopy, "build", autospec=True)
    @patch("tapir.mail.views.email_configurations.build_email", autospec=True)
    @patch("tapir.mail.views.email_configurations.get_object_or_404", autospec=True)
    def test_sendTestMail_bccCopyBuilt_sendsBccCopy(
        self,
        mock_get_object_or_404: MagicMock,
        _: MagicMock,
        mock_build_bcc_copy: MagicMock,
        __: MagicMock,
        ___: MagicMock,
    ):
        mock_request = Mock()
        mock_request.data.get.return_value = ["test@test.de"]
        mock_get_object_or_404.return_value = self._build_email_configuration_version()

        EmailConfigurationVersionViewSet().send_test_email(mock_request, 123)

        mock_build_bcc_copy.return_value.send.assert_called_once_with()

    @staticmethod
    def _build_email_configuration_version() -> EmailConfigurationVersion:
        return EmailConfigurationVersionFactory.build(
            id=123,
            content="<mjml><mj-body><mj-text>Test Email<mj-body><mj-text></mjml>",
            subject="TEST_SUBJECT",
        )
