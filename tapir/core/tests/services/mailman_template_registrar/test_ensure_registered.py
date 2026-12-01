from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call, patch

from django.test import override_settings

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.services.mailman.mailman_template_credentials_provider import (
    MailmanTemplateCredentialsProvider,
)
from tapir.core.services.mailman.mailman_template_registrar import (
    MailmanTemplateRegistrar,
)
from tapir.core.services.mailman.tapir_mailman_client import TapirMailmanClient
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@override_settings(
    MAILING_LIST_DOMAIN="lists.example.com",
    MAILMAN_TEMPLATE_BASE_URL="https://tapir.example",
)
@patch.object(
    MailmanTemplateRegistrar, "_build_version", autospec=True, return_value="v1"
)
@patch.object(TapirMailmanClient, "get_domain", autospec=True)
class TestEnsureRegistered(TapirUnitTest):
    @staticmethod
    def _build_expected_uri(template_name: MailmanTemplateName) -> str:
        return f"https://tapir.example/core/mailman_templates/v1/list/$list_id/{template_name}"

    @classmethod
    def _build_up_to_date_templates(cls) -> list[SimpleNamespace]:
        credentials = MailmanTemplateCredentialsProvider.get_credentials()
        return [
            SimpleNamespace(
                name=template_name.value,
                uri=cls._build_expected_uri(template_name=template_name),
                username=credentials.username,
                password=credentials.password,
            )
            for template_name in MailmanTemplateName
        ]

    def test_ensureRegistered_nothingRegistered_registersAllManagedTemplates(
        self, mock_get_domain: MagicMock, _: MagicMock
    ):
        domain = Mock(templates=[])
        mock_get_domain.return_value = domain
        credentials = MailmanTemplateCredentialsProvider.get_credentials()

        MailmanTemplateRegistrar.ensure_registered(cache={})

        self.assertEqual(
            [
                call(
                    template_name=template_name,
                    uri=self._build_expected_uri(template_name=template_name),
                    username=credentials.username,
                    password=credentials.password,
                )
                for template_name in MailmanTemplateName
            ],
            domain.set_template.call_args_list,
        )

    def test_ensureRegistered_everythingUpToDate_setsNothing(
        self, mock_get_domain: MagicMock, _: MagicMock
    ):
        domain = Mock(templates=self._build_up_to_date_templates())
        mock_get_domain.return_value = domain

        MailmanTemplateRegistrar.ensure_registered(cache={})

        domain.set_template.assert_not_called()

    def test_ensureRegistered_oneFieldDiffers_setsOnlyThatTemplate(
        self, mock_get_domain: MagicMock, _: MagicMock
    ):
        for field in ["uri", "username", "password"]:
            with self.subTest(field=field):
                templates = self._build_up_to_date_templates()
                setattr(templates[2], field, "outdated")
                domain = Mock(templates=templates)
                mock_get_domain.return_value = domain

                MailmanTemplateRegistrar.ensure_registered(cache={})

                domain.set_template.assert_called_once()
                self.assertEqual(
                    list(MailmanTemplateName)[2],
                    domain.set_template.call_args.kwargs["template_name"],
                )

    def test_ensureRegistered_unmanagedTemplateRegistered_leavesItAlone(
        self, mock_get_domain: MagicMock, _: MagicMock
    ):
        unmanaged = SimpleNamespace(
            name="list:user:notice:probe",
            uri="https://other.example/probe",
            username=None,
            password=None,
        )
        domain = Mock(templates=self._build_up_to_date_templates() + [unmanaged])
        mock_get_domain.return_value = domain

        MailmanTemplateRegistrar.ensure_registered(cache={})

        domain.set_template.assert_not_called()
