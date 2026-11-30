from django.conf import settings
from django.urls import reverse

from tapir.core.mailman_templates.mailman_template_info import (
    SUBSCRIPTION_MANAGEMENT_URL_PLACEHOLDER,
)
from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.services.mailman.mailman_template_default_text_loader import (
    MailmanTemplateDefaultTextLoader,
)
from tapir.utils.services.tapir_cache import TapirCache


class MailingListTemplateTextBuilder:
    @classmethod
    def build_text(
        cls, template_name: MailmanTemplateName, list_id: str, cache: dict
    ) -> str:
        text = cls._get_raw_text(
            template_name=template_name, list_id=list_id, cache=cache
        )
        url = settings.SITE_URL + reverse("core:subscription_management_link_request")
        for placeholder in (
            f"${{{SUBSCRIPTION_MANAGEMENT_URL_PLACEHOLDER}}}",
            f"${SUBSCRIPTION_MANAGEMENT_URL_PLACEHOLDER}",
        ):
            text = text.replace(placeholder, url)
        return text

    @staticmethod
    def _get_raw_text(
        template_name: MailmanTemplateName, list_id: str, cache: dict
    ) -> str:
        for override_list_id in (list_id, None):
            override = TapirCache.get_mailing_list_template(
                template_name=template_name, list_id=override_list_id, cache=cache
            )
            if override is not None:
                return override.text
        return MailmanTemplateDefaultTextLoader.load(template_name=template_name)
