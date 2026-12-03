from dataclasses import dataclass

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName

SUBSCRIPTION_MANAGEMENT_URL_PLACEHOLDER = "subscription_management_url"

_LIST_PLACEHOLDERS = (
    "display_name",
    "listname",
    "short_listname",
    "domain",
    "description",
    "owner_email",
    SUBSCRIPTION_MANAGEMENT_URL_PLACEHOLDER,
)


@dataclass(frozen=True)
class MailmanTemplateInfo:
    label: str
    placeholders: tuple[str, ...]


MAILMAN_TEMPLATE_INFOS: dict[MailmanTemplateName, MailmanTemplateInfo] = {
    MailmanTemplateName.REGULAR_HEADER: MailmanTemplateInfo(
        label="Kopfzeile jeder Nachricht", placeholders=_LIST_PLACEHOLDERS
    ),
    MailmanTemplateName.REGULAR_FOOTER: MailmanTemplateInfo(
        label="Fußzeile jeder Nachricht", placeholders=_LIST_PLACEHOLDERS
    ),
    MailmanTemplateName.WELCOME: MailmanTemplateInfo(
        label="Willkommensnachricht",
        placeholders=_LIST_PLACEHOLDERS + ("user_name", "user_email"),
    ),
    MailmanTemplateName.GOODBYE: MailmanTemplateInfo(
        label="Abmeldebestätigung",
        placeholders=_LIST_PLACEHOLDERS + ("user_email",),
    ),
    MailmanTemplateName.INVITE: MailmanTemplateInfo(
        label="Einladung", placeholders=_LIST_PLACEHOLDERS + ("user_email",)
    ),
    MailmanTemplateName.HOLD: MailmanTemplateInfo(
        label="Nachricht zurückgehalten",
        placeholders=_LIST_PLACEHOLDERS + ("subject", "reasons"),
    ),
    # Mailman expands this one without the list placeholders, and listname is the display name.
    MailmanTemplateName.REJECTED: MailmanTemplateInfo(
        label="Nachricht automatisch abgelehnt",
        placeholders=(
            "listname",
            "reasons",
            SUBSCRIPTION_MANAGEMENT_URL_PLACEHOLDER,
        ),
    ),
    MailmanTemplateName.REFUSE: MailmanTemplateInfo(
        label="Nachricht oder Anmeldung von Moderator:in abgelehnt",
        placeholders=_LIST_PLACEHOLDERS + ("request", "reason"),
    ),
}
