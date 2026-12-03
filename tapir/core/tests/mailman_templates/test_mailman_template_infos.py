from tapir.core.mailman_templates.mailman_template_info import MAILMAN_TEMPLATE_INFOS
from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMailmanTemplateInfos(TapirUnitTest):
    def test_mailmanTemplateInfos_default_hasAnEntryForEveryTemplateName(self):
        self.assertEqual(set(MailmanTemplateName), set(MAILMAN_TEMPLATE_INFOS.keys()))
