from urllib.error import HTTPError

from mailmanclient import MailingList
from rest_framework import status

from tapir.core.services.mailman.tapir_mailman_client import TapirMailmanClient


class MailingListSubscriptionChecker:
    @classmethod
    def is_member_subscribed_to_list(cls, email: str, mailing_list: MailingList):
        return len(mailing_list.find_members(address=email, role="member")) > 0

    @classmethod
    def is_member_waiting_for_confirmation(cls, email: str, mailing_list: MailingList):
        return any(request["email"] == email for request in mailing_list.requests)

    @classmethod
    def get_subscribed_list_ids(cls, email: str, cache: dict) -> set[str]:
        try:
            address = TapirMailmanClient.get_client(cache=cache).get_address(email)
        except HTTPError as error:
            if error.code != status.HTTP_404_NOT_FOUND:
                raise
            return set()

        if address.user is None:
            return set()

        return {
            membership.list_id
            for membership in address.user.subscriptions
            if membership.role == "member" and membership.email.lower() == email.lower()
        }
