from enum import StrEnum


class MailmanTemplateName(StrEnum):
    REGULAR_HEADER = "list:member:regular:header"
    REGULAR_FOOTER = "list:member:regular:footer"
    WELCOME = "list:user:notice:welcome"
    GOODBYE = "list:user:notice:goodbye"
    INVITE = "list:user:action:invite"
    HOLD = "list:user:notice:hold"
    REJECTED = "list:user:notice:rejected"
    REFUSE = "list:user:notice:refuse"
