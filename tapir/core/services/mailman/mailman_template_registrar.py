import hashlib
import json

from django.conf import settings
from django.urls import reverse

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.services.mailman.mailman_template_credentials_provider import (
    MailmanTemplateCredentialsProvider,
)
from tapir.core.services.mailman.mailman_template_default_text_loader import (
    MailmanTemplateDefaultTextLoader,
)
from tapir.core.services.mailman.tapir_mailman_client import TapirMailmanClient
from tapir.utils.services.tapir_cache import TapirCache


class MailmanTemplateRegistrar:
    @classmethod
    def ensure_registered(cls, cache: dict) -> None:
        domain = TapirMailmanClient.get_domain(cache=cache)
        registered_templates_by_name = {
            template.name: template for template in domain.templates
        }
        credentials = MailmanTemplateCredentialsProvider.get_credentials()
        version = cls._build_version(cache=cache)

        for template_name in MailmanTemplateName:
            uri = cls._build_uri(template_name=template_name, version=version)
            registered = registered_templates_by_name.get(template_name)
            if (
                registered is not None
                and registered.uri == uri
                and registered.username == credentials.username
                and registered.password == credentials.password
            ):
                continue
            domain.set_template(
                template_name=template_name,
                uri=uri,
                username=credentials.username,
                password=credentials.password,
            )

    @staticmethod
    def _build_version(cache: dict) -> str:
        defaults = {
            template_name: MailmanTemplateDefaultTextLoader.load(
                template_name=template_name
            )
            for template_name in MailmanTemplateName
        }
        overrides = sorted(
            (template.template_name, template.list_id or "", template.text)
            for template in TapirCache.get_all_mailing_list_templates(cache=cache)
        )
        serialized = json.dumps([defaults, overrides], sort_keys=True)
        return hashlib.sha256(serialized.encode()).hexdigest()[:12]

    @staticmethod
    def _build_uri(template_name: MailmanTemplateName, version: str) -> str:
        return settings.MAILMAN_TEMPLATE_BASE_URL + reverse(
            "core:mailman_template",
            kwargs={
                "version": version,
                "list_id": "$list_id",
                "template_name": template_name,
            },
        )
