from typing import Callable
from unittest.mock import MagicMock, patch

from django.test import override_settings

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.models import MailingListTemplate
from tapir.core.services.mailman.mailing_list_template_text_builder import (
    MailingListTemplateTextBuilder,
)
from tapir.core.services.mailman.mailman_template_default_text_loader import (
    MailmanTemplateDefaultTextLoader,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@override_settings(SITE_URL="https://tapir.example")
@patch.object(
    MailmanTemplateDefaultTextLoader,
    "load",
    autospec=True,
    return_value="default text",
)
@patch.object(TapirCache, "get_mailing_list_template", autospec=True, return_value=None)
class TestBuildText(TapirUnitTest):
    @staticmethod
    def _build_overrides_side_effect(
        texts_by_list_id: dict[str | None, str],
    ) -> Callable[..., MailingListTemplate | None]:
        def side_effect(
            template_name: MailmanTemplateName, list_id: str | None, cache: dict
        ) -> MailingListTemplate | None:
            if list_id not in texts_by_list_id:
                return None
            return MailingListTemplate(
                template_name=template_name,
                list_id=list_id,
                text=texts_by_list_id[list_id],
            )

        return side_effect

    def test_buildText_listOverrideExists_returnsListOverride(
        self, mock_get_mailing_list_template: MagicMock, _: MagicMock
    ):
        mock_get_mailing_list_template.side_effect = self._build_overrides_side_effect(
            {"list.example.com": "list text", None: "instance text"}
        )

        text = MailingListTemplateTextBuilder.build_text(
            template_name=MailmanTemplateName.WELCOME,
            list_id="list.example.com",
            cache={},
        )

        self.assertEqual("list text", text)

    def test_buildText_onlyInstanceOverrideExists_returnsInstanceOverride(
        self, mock_get_mailing_list_template: MagicMock, _: MagicMock
    ):
        mock_get_mailing_list_template.side_effect = self._build_overrides_side_effect(
            {None: "instance text"}
        )

        text = MailingListTemplateTextBuilder.build_text(
            template_name=MailmanTemplateName.WELCOME,
            list_id="list.example.com",
            cache={},
        )

        self.assertEqual("instance text", text)

    def test_buildText_noOverride_returnsCodeDefault(
        self, _: MagicMock, mock_load: MagicMock
    ):
        text = MailingListTemplateTextBuilder.build_text(
            template_name=MailmanTemplateName.WELCOME,
            list_id="list.example.com",
            cache={},
        )

        self.assertEqual("default text", text)
        mock_load.assert_called_once_with(template_name=MailmanTemplateName.WELCOME)

    def test_buildText_emptyListOverride_returnsEmptyText(
        self, mock_get_mailing_list_template: MagicMock, _: MagicMock
    ):
        mock_get_mailing_list_template.side_effect = self._build_overrides_side_effect(
            {"list.example.com": "", None: "instance text"}
        )

        text = MailingListTemplateTextBuilder.build_text(
            template_name=MailmanTemplateName.REGULAR_FOOTER,
            list_id="list.example.com",
            cache={},
        )

        self.assertEqual("", text)

    def test_buildText_textContainsPlaceholders_replacesOnlyTheSubscriptionManagementUrl(
        self, _: MagicMock, mock_load: MagicMock
    ):
        mock_load.return_value = (
            "a $subscription_management_url b ${subscription_management_url}"
            " c $display_name $$5"
        )

        text = MailingListTemplateTextBuilder.build_text(
            template_name=MailmanTemplateName.REGULAR_FOOTER,
            list_id="list.example.com",
            cache={},
        )

        self.assertEqual(
            "a https://tapir.example/core/subscription_management_link_request"
            " b https://tapir.example/core/subscription_management_link_request"
            " c $display_name $$5",
            text,
        )
