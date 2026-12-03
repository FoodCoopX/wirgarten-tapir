from tapir.core.mailman_templates.mailman_template_info import MAILMAN_TEMPLATE_INFOS
from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.services.mailman.mailman_template_default_text_loader import (
    MailmanTemplateDefaultTextLoader,
)
from tapir.utils.services.tapir_cache import TapirCache


class MailingListTemplateSerializerDataBuilder:
    @classmethod
    def build_serializer_data(cls, list_id: str | None, cache: dict) -> list[dict]:
        return [
            {
                "template_name": template_name,
                "label": MAILMAN_TEMPLATE_INFOS[template_name].label,
                "placeholders": list(
                    MAILMAN_TEMPLATE_INFOS[template_name].placeholders
                ),
                "default_text": MailmanTemplateDefaultTextLoader.load(
                    template_name=template_name
                ),
                "instance_text": cls._get_override_text(
                    template_name=template_name, list_id=None, cache=cache
                ),
                "list_text": (
                    None
                    if list_id is None
                    else cls._get_override_text(
                        template_name=template_name, list_id=list_id, cache=cache
                    )
                ),
            }
            for template_name in MailmanTemplateName
        ]

    @staticmethod
    def _get_override_text(
        template_name: MailmanTemplateName, list_id: str | None, cache: dict
    ) -> str | None:
        override = TapirCache.get_mailing_list_template(
            template_name=template_name, list_id=list_id, cache=cache
        )
        return None if override is None else override.text
