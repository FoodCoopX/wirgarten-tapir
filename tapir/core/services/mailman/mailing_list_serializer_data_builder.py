from mailmanclient import MailingList

from tapir.core.services.mailman.mailing_list_settings_updater import (
    MailingListSettingsUpdater,
)


class MailingListSerializerDataBuilder:
    @classmethod
    def build_serializer_data(cls, mailing_list: MailingList):
        return {
            "name": mailing_list.fqdn_listname,
            "display_name": mailing_list.display_name,
            "advertised": mailing_list.advertised,
            "moderated": MailingListSettingsUpdater.is_moderated(mailing_list),
            "description": mailing_list.description,
        }

    @classmethod
    def build_admin_serializer_data(cls, mailing_list: MailingList):
        return {
            **cls.build_serializer_data(mailing_list),
            "nb_recipients": mailing_list.member_count
            + mailing_list.get_requests_count(),
            "nb_held_messages": mailing_list.get_held_count(),
        }
