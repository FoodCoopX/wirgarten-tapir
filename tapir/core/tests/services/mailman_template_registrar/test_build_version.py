from unittest.mock import MagicMock, patch

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.models import MailingListTemplate
from tapir.core.services.mailman.mailman_template_default_text_loader import (
    MailmanTemplateDefaultTextLoader,
)
from tapir.core.services.mailman.mailman_template_registrar import (
    MailmanTemplateRegistrar,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    MailmanTemplateDefaultTextLoader, "load", autospec=True, return_value="default"
)
@patch.object(
    TapirCache, "get_all_mailing_list_templates", autospec=True, return_value=[]
)
class TestBuildVersion(TapirUnitTest):
    @staticmethod
    def _build_override(text: str) -> MailingListTemplate:
        return MailingListTemplate(
            template_name=MailmanTemplateName.WELCOME,
            list_id="list.example.com",
            text=text,
        )

    def test_buildVersion_sameTexts_returnsSameShortVersion(
        self, _: MagicMock, __: MagicMock
    ):
        version = MailmanTemplateRegistrar._build_version(cache={})

        self.assertEqual(version, MailmanTemplateRegistrar._build_version(cache={}))
        self.assertEqual(12, len(version))

    def test_buildVersion_overrideTextChanges_returnsDifferentVersion(
        self, mock_get_all_mailing_list_templates: MagicMock, _: MagicMock
    ):
        mock_get_all_mailing_list_templates.return_value = [
            self._build_override(text="a")
        ]
        version_a = MailmanTemplateRegistrar._build_version(cache={})
        mock_get_all_mailing_list_templates.return_value = [
            self._build_override(text="b")
        ]
        version_b = MailmanTemplateRegistrar._build_version(cache={})

        self.assertNotEqual(version_a, version_b)

    def test_buildVersion_defaultTextChanges_returnsDifferentVersion(
        self, _: MagicMock, mock_load: MagicMock
    ):
        version_a = MailmanTemplateRegistrar._build_version(cache={})
        mock_load.return_value = "other default"
        version_b = MailmanTemplateRegistrar._build_version(cache={})

        self.assertNotEqual(version_a, version_b)

    def test_buildVersion_overrideAdded_returnsDifferentVersion(
        self, mock_get_all_mailing_list_templates: MagicMock, _: MagicMock
    ):
        version_a = MailmanTemplateRegistrar._build_version(cache={})
        mock_get_all_mailing_list_templates.return_value = [
            self._build_override(text="default")
        ]
        version_b = MailmanTemplateRegistrar._build_version(cache={})

        self.assertNotEqual(version_a, version_b)
