import logging
from typing import Any

from django.conf import settings

from tapir.core.services.mailman.mailman_template_registrar import (
    MailmanTemplateRegistrar,
)
from tapir.core.services.mailman.tapir_mailman_client import TapirMailmanClient

LOG = logging.getLogger(__name__)


class MailmanTemplatePostMigrateHandler:
    @staticmethod
    def register_templates(**_: Any) -> None:
        if not settings.MAILING_LISTS_ENABLED:
            return
        cache = {}
        try:
            TapirMailmanClient.ensure_instance_domain_exists(cache=cache)
            MailmanTemplateRegistrar.ensure_registered(cache=cache)
        except Exception:
            # Mailman being unavailable must not prevent Tapir from starting.
            LOG.exception("Registering the Mailman templates failed")
