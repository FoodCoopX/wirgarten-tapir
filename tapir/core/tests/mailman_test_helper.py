import unittest
from email.message import Message
from urllib.error import HTTPError
from dataclasses import dataclass, field
from unittest.mock import patch, Mock, PropertyMock

from django.conf import settings

from tapir.core.models import generate_id
from tapir.core.services.mailman.tapir_mailman_client import TapirMailmanClient


@dataclass
class MockHeldMessageData:
    request_id: int
    sender: str = field(default="sender@example.com")
    subject: str = field(default="Subject")
    reason: str = field(default="The message comes from a moderated member")
    hold_date: str = field(default="2026-10-22T14:04:18.570413")
    msg: str = field(default="From: sender@example.com\nSubject: Subject\n\nBody\n")


@dataclass
class MockMailingListData:
    name: str
    confirmed_recipients: list[str] = field(default_factory=list)
    unconfirmed_recipients: list[str] = field(default_factory=list)
    advertised: bool = field(default=False)
    display_name: str | None = field(default=None)
    moderated: bool = field(default=False)
    held_messages: list[MockHeldMessageData] = field(default_factory=list)
    description: str = field(default="")


class MockListSettings:
    def __init__(self, mock_list: Mock):
        self._settings = {}
        self.save = Mock(side_effect=lambda: self.apply_to_list(mock_list))

    def apply_to_list(self, mock_list: Mock):
        mock_list.advertised = self._settings.get("advertised")
        mock_list.display_name = self._settings.get("display_name")
        mock_list.description = self._settings.get("description")

    def __getitem__(self, key):
        return self._settings.get(key)

    def __setitem__(self, key, value):
        self._settings[key] = value


class MailmanTestHelper:
    @classmethod
    def mock_domain(
        cls, test: unittest.TestCase, mailing_list_datas: list[MockMailingListData]
    ) -> Mock:
        if not hasattr(test, "mock_client"):
            patcher_client = patch.object(TapirMailmanClient, "get_client")
            test.mock_get_client = patcher_client.start()
            test.addCleanup(patcher_client.stop)

        client = Mock()
        test.mock_get_client.return_value = client
        domain = Mock()
        client.get_domain.return_value = domain
        domain.lists = [
            cls.build_mock_list(mailing_list) for mailing_list in mailing_list_datas
        ]

        def create_list(list_name):
            created_list = cls.build_mock_list(MockMailingListData(name=list_name))
            domain.lists.append(created_list)
            return created_list

        domain.create_list.side_effect = create_list
        client.get_address.side_effect = lambda email: cls.build_mock_address(
            domain=domain, email=email
        )
        return domain

    @staticmethod
    def build_mock_address(domain: Mock, email: str) -> Mock:
        return Mock(
            user=Mock(
                subscriptions=[
                    Mock(email=member.email, list_id=mock_list.list_id, role="member")
                    for mock_list in domain.lists
                    for member in mock_list.members
                    if member.email == email
                ]
            )
        )

    @classmethod
    def moderate_mock_message(cls, mock_list: Mock, request_id: int):
        if request_id not in {held.request_id for held in mock_list.held}:
            raise cls.build_not_found_error()

    @staticmethod
    def build_not_found_error() -> HTTPError:
        return HTTPError(url="", code=404, msg="Not Found", hdrs=Message(), fp=None)

    @classmethod
    def mark_mock_list_deleted(cls, mock_list: Mock):
        # Like mailmanclient, a deleted list refetches its data on access, which Mailman answers with 404.
        for attribute in ["list_id", "fqdn_listname"]:
            setattr(
                type(mock_list),
                attribute,
                PropertyMock(side_effect=cls.build_not_found_error()),
            )

    @classmethod
    def build_mock_list(cls, mailing_list_data: MockMailingListData):
        mock_list = Mock()
        mock_list.fqdn_listname = (
            f"{mailing_list_data.name}@{settings.MAILING_LIST_DOMAIN}"
        )
        mock_list.list_name = mailing_list_data.name
        mock_list.list_id = f"{mailing_list_data.name}.{settings.MAILING_LIST_DOMAIN}"
        mock_list.members = [
            Mock(email=recipient)
            for recipient in mailing_list_data.confirmed_recipients
        ]
        mock_list.find_members.side_effect = lambda address, role: [
            member
            for member in mock_list.members
            if role == "member" and member.email == address
        ]
        mock_list.requests = [
            {"email": recipient, "token": generate_id()}
            for recipient in mailing_list_data.unconfirmed_recipients
        ]
        mock_list.held = [
            Mock(**vars(held_message))
            for held_message in mailing_list_data.held_messages
        ]
        mock_list.member_count = len(mock_list.members)
        mock_list.get_requests_count.return_value = len(mock_list.requests)
        mock_list.get_held_count.return_value = len(mock_list.held)
        mock_list.moderate_message.side_effect = (
            lambda request_id, action: cls.moderate_mock_message(mock_list, request_id)
        )
        mock_list.settings = MockListSettings(mock_list)
        mock_list.settings["advertised"] = mailing_list_data.advertised
        mock_list.settings["display_name"] = (
            mailing_list_data.display_name or mailing_list_data.name.capitalize()
        )
        mock_list.settings["description"] = mailing_list_data.description
        mock_list.settings["default_member_action"] = (
            "hold" if mailing_list_data.moderated else "defer"
        )
        mock_list.settings.apply_to_list(mock_list)
        mock_list.delete.side_effect = lambda: cls.mark_mock_list_deleted(mock_list)

        return mock_list
