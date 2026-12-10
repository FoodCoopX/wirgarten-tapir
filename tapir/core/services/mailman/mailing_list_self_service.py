from django.http import Http404
from mailmanclient import MailingList
from rest_framework.exceptions import ValidationError

from tapir.core.services.former_member_address_provider import (
    FormerMemberAddressProvider,
)
from tapir.core.services.mailman.mailing_list_serializer_data_builder import (
    MailingListSerializerDataBuilder,
)
from tapir.core.services.mailman.mailing_list_subscription_checker import (
    MailingListSubscriptionChecker,
)
from tapir.core.services.mailman.tapir_mailman_client import TapirMailmanClient
from tapir.core.services.mailman.visible_mailing_list import VisibleMailingList
from tapir.wirgarten.utils import get_now


class MailingListSelfService:
    @classmethod
    def build_list_data(
        cls, email: str, include_advertised_lists: bool, cache: dict
    ) -> dict:
        belongs_to_former_member, visible_lists = cls._get_visible_lists(
            email=email, include_advertised_lists=include_advertised_lists, cache=cache
        )
        return {
            "belongs_to_former_member": belongs_to_former_member,
            "available_lists": [
                MailingListSerializerDataBuilder.build_serializer_data(
                    visible_list.mailing_list
                )
                for visible_list in visible_lists
            ],
            "subscribed_lists": [
                visible_list.mailing_list.fqdn_listname
                for visible_list in visible_lists
                if visible_list.is_subscribed
            ],
            "waiting_for_confirmation_lists": [
                visible_list.mailing_list.fqdn_listname
                for visible_list in visible_lists
                if visible_list.is_invited
            ],
        }

    @classmethod
    def build_summary(
        cls, email: str, include_advertised_lists: bool, cache: dict
    ) -> dict:
        belongs_to_former_member, visible_lists = cls._get_visible_lists(
            email=email, include_advertised_lists=include_advertised_lists, cache=cache
        )
        return {
            "belongs_to_former_member": belongs_to_former_member,
            "nb_available_lists": len(visible_lists),
            "subscribed_lists": [
                cls._build_summary_entry(visible_list.mailing_list)
                for visible_list in visible_lists
                if visible_list.is_subscribed
            ],
            "invitations": [
                cls._build_summary_entry(visible_list.mailing_list)
                for visible_list in visible_lists
                if visible_list.is_invited
            ],
        }

    @staticmethod
    def _build_summary_entry(mailing_list: MailingList) -> dict:
        return {
            "name": mailing_list.fqdn_listname,
            "display_name": mailing_list.display_name,
            "advertised": mailing_list.advertised,
        }

    @classmethod
    def _get_visible_lists(
        cls, email: str, include_advertised_lists: bool, cache: dict
    ) -> tuple[bool, list[VisibleMailingList]]:
        belongs_to_former_member = FormerMemberAddressProvider.is_former_member_address(
            address=email, reference_datetime=get_now(cache=cache), cache=cache
        )
        include_advertised_lists = (
            include_advertised_lists and not belongs_to_former_member
        )
        subscribed_list_ids = MailingListSubscriptionChecker.get_subscribed_list_ids(
            email=email, cache=cache
        )
        visible_lists = []
        for mailing_list in TapirMailmanClient.get_domain(cache=cache).lists:
            visible_list = VisibleMailingList(
                mailing_list=mailing_list,
                is_subscribed=mailing_list.list_id in subscribed_list_ids,
                is_invited=MailingListSubscriptionChecker.is_member_waiting_for_confirmation(
                    email=email, mailing_list=mailing_list
                ),
            )
            if (
                visible_list.is_subscribed
                or visible_list.is_invited
                or (include_advertised_lists and mailing_list.advertised)
            ):
                visible_lists.append(visible_list)

        return belongs_to_former_member, visible_lists

    @staticmethod
    def subscribe(email: str, mailing_list: MailingList):
        if not mailing_list.settings["advertised"]:
            raise Http404(f"Keine Liste mit Name {mailing_list.listname} gefunden")

        if MailingListSubscriptionChecker.is_member_subscribed_to_list(
            email=email, mailing_list=mailing_list
        ):
            raise ValidationError(
                f"Die Adresse {email} ist schon zu Liste {mailing_list.fqdn_listname} angemeldet"
            )

        mailing_list.subscribe(
            address=email,
            invitation=False,
            pre_confirmed=True,
            pre_verified=True,
        )

    @staticmethod
    def unsubscribe(email: str, mailing_list: MailingList):
        if not MailingListSubscriptionChecker.is_member_subscribed_to_list(
            email=email, mailing_list=mailing_list
        ):
            raise ValidationError(
                f"Die Adresse {email} ist nicht zu {mailing_list.fqdn_listname} angemeldet"
            )

        mailing_list.unsubscribe(email=email, pre_confirmed=True, pre_approved=True)

    @classmethod
    def accept_invitation(cls, email: str, mailing_list: MailingList):
        mailing_list.accept_request(
            request_id=cls._get_invitation_token(email=email, mailing_list=mailing_list)
        )

    @classmethod
    def reject_invitation(cls, email: str, mailing_list: MailingList):
        mailing_list.reject_request(
            request_id=cls._get_invitation_token(email=email, mailing_list=mailing_list)
        )

    @staticmethod
    def _get_invitation_token(email: str, mailing_list: MailingList) -> str:
        for request in mailing_list.requests:
            if request["email"] == email:
                return request["token"]

        raise ValidationError(
            f"Die Adresse {email} ist nicht zu {mailing_list.fqdn_listname} eingeladen"
        )
