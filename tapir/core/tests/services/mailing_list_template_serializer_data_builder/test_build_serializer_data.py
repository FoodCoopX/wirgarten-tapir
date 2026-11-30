from typing import Callable
from unittest.mock import MagicMock, patch

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.models import MailingListTemplate
from tapir.core.services.mailman.mailing_list_template_serializer_data_builder import (
    MailingListTemplateSerializerDataBuilder,
)
from tapir.core.services.mailman.mailman_template_default_text_loader import (
    MailmanTemplateDefaultTextLoader,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    MailmanTemplateDefaultTextLoader, "load", autospec=True, return_value="default"
)
@patch.object(TapirCache, "get_mailing_list_template", autospec=True)
class TestBuildSerializerData(TapirUnitTest):
    @staticmethod
    def _build_overrides_side_effect() -> Callable[..., MailingListTemplate | None]:
        overrides = {
            (MailmanTemplateName.WELCOME, None): "instance welcome",
            (MailmanTemplateName.WELCOME, "list.example.com"): "list welcome",
            (MailmanTemplateName.GOODBYE, "list.example.com"): "",
        }

        def side_effect(
            template_name: MailmanTemplateName, list_id: str | None, cache: dict
        ) -> MailingListTemplate | None:
            text = overrides.get((template_name, list_id))
            if text is None:
                return None
            return MailingListTemplate(
                template_name=template_name, list_id=list_id, text=text
            )

        return side_effect

    def test_buildSerializerData_withListId_returnsAllLevelsPerTemplate(
        self, mock_get_mailing_list_template: MagicMock, _: MagicMock
    ):
        mock_get_mailing_list_template.side_effect = self._build_overrides_side_effect()

        data = MailingListTemplateSerializerDataBuilder.build_serializer_data(
            list_id="list.example.com", cache={}
        )

        self.assertEqual(list(MailmanTemplateName), [e["template_name"] for e in data])
        entries = {entry["template_name"]: entry for entry in data}
        self.assertEqual(
            {
                "template_name": MailmanTemplateName.WELCOME,
                "label": "Willkommensnachricht",
                "placeholders": [
                    "display_name",
                    "listname",
                    "short_listname",
                    "domain",
                    "description",
                    "owner_email",
                    "subscription_management_url",
                    "user_name",
                    "user_email",
                ],
                "default_text": "default",
                "instance_text": "instance welcome",
                "list_text": "list welcome",
            },
            entries[MailmanTemplateName.WELCOME],
        )
        self.assertIsNone(entries[MailmanTemplateName.GOODBYE]["instance_text"])
        self.assertEqual("", entries[MailmanTemplateName.GOODBYE]["list_text"])

    def test_buildSerializerData_withoutListId_listTextIsNone(
        self, mock_get_mailing_list_template: MagicMock, _: MagicMock
    ):
        mock_get_mailing_list_template.side_effect = self._build_overrides_side_effect()

        data = MailingListTemplateSerializerDataBuilder.build_serializer_data(
            list_id=None, cache={}
        )

        self.assertEqual(
            [None] * len(MailmanTemplateName), [e["list_text"] for e in data]
        )
        entries = {entry["template_name"]: entry for entry in data}
        self.assertEqual(
            "instance welcome", entries[MailmanTemplateName.WELCOME]["instance_text"]
        )
