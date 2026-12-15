from dataclasses import dataclass

from mailmanclient import MailingList


@dataclass
class VisibleMailingList:
    mailing_list: MailingList
    is_subscribed: bool
    is_invited: bool
