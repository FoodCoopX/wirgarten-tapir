from pathlib import Path

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName

DEFAULTS_DIRECTORY = Path(__file__).parents[2] / "mailman_templates" / "defaults"


class MailmanTemplateDefaultTextLoader:
    @staticmethod
    def load(template_name: MailmanTemplateName) -> str:
        file_name = template_name.replace(":", "-") + ".txt"
        return (DEFAULTS_DIRECTORY / file_name).read_text(encoding="utf-8")
