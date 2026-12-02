import re

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.services.mailman.mailman_template_default_text_loader import (
    MailmanTemplateDefaultTextLoader,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestLoad(TapirUnitTest):
    FORBIDDEN_PATTERNS = [
        r"-request",
        r"-leave",
        r"request_email",
        r"list_requests",
        r"confirm",
        r"\bhelp\b",
        r"passwor",
        r"postorius",
    ]

    def test_load_default_returnsTheTextOfTheGivenTemplate(self):
        text = MailmanTemplateDefaultTextLoader.load(
            template_name=MailmanTemplateName.WELCOME
        )

        self.assertTrue(
            text.startswith('Willkommen auf der Mailingliste "${display_name}"!')
        )

    def test_load_default_everyTemplateHasADefault(self):
        for template_name in MailmanTemplateName:
            with self.subTest(template_name=template_name):
                MailmanTemplateDefaultTextLoader.load(template_name=template_name)

    def test_load_default_noDefaultMentionsEmailCommandsOrPostorius(self):
        for template_name in MailmanTemplateName:
            text = MailmanTemplateDefaultTextLoader.load(template_name=template_name)
            for pattern in self.FORBIDDEN_PATTERNS:
                with self.subTest(template_name=template_name, pattern=pattern):
                    self.assertIsNone(re.search(pattern, text, re.IGNORECASE))
