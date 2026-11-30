from unittest.mock import MagicMock, patch

from django.test import override_settings
from mailmanclient import MailmanConnectionError

from tapir.core.services.mailman.mailman_template_post_migrate_handler import (
    MailmanTemplatePostMigrateHandler,
)
from tapir.core.services.mailman.mailman_template_registrar import (
    MailmanTemplateRegistrar,
)
from tapir.core.services.mailman.tapir_mailman_client import TapirMailmanClient
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(MailmanTemplateRegistrar, "ensure_registered", autospec=True)
@patch.object(TapirMailmanClient, "ensure_instance_domain_exists", autospec=True)
class TestRegisterTemplates(TapirUnitTest):
    @override_settings(MAILING_LISTS_ENABLED=True)
    def test_registerTemplates_mailingListsEnabled_ensuresDomainAndRegistersTemplates(
        self,
        mock_ensure_instance_domain_exists: MagicMock,
        mock_ensure_registered: MagicMock,
    ):
        MailmanTemplatePostMigrateHandler.register_templates(sender=None)

        mock_ensure_instance_domain_exists.assert_called_once_with(cache={})
        mock_ensure_registered.assert_called_once_with(cache={})

    @override_settings(MAILING_LISTS_ENABLED=False)
    def test_registerTemplates_mailingListsDisabled_doesNothing(
        self,
        mock_ensure_instance_domain_exists: MagicMock,
        mock_ensure_registered: MagicMock,
    ):
        MailmanTemplatePostMigrateHandler.register_templates(sender=None)

        mock_ensure_instance_domain_exists.assert_not_called()
        mock_ensure_registered.assert_not_called()

    @override_settings(MAILING_LISTS_ENABLED=True)
    def test_registerTemplates_mailmanFails_logsAndDoesNotRaise(
        self, _: MagicMock, mock_ensure_registered: MagicMock
    ):
        mock_ensure_registered.side_effect = MailmanConnectionError("test error")

        with self.assertLogs(
            "tapir.core.services.mailman.mailman_template_post_migrate_handler",
            level="ERROR",
        ) as logs:
            MailmanTemplatePostMigrateHandler.register_templates(sender=None)

        self.assertIn("Registering the Mailman templates failed", logs.output[0])
