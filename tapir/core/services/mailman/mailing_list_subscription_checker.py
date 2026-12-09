from mailmanclient import MailingList


class MailingListSubscriptionChecker:
    @classmethod
    def is_member_subscribed_to_list(cls, email: str, mailing_list: MailingList):
        return len(mailing_list.find_members(address=email, role="member")) > 0

    @classmethod
    def is_member_waiting_for_confirmation(cls, email: str, mailing_list: MailingList):
        return any(request["email"] == email for request in mailing_list.requests)
