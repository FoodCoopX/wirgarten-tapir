from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.core.tests.mailman_test_helper import (
    MailmanTestHelper,
    MockHeldMessageData,
    MockMailingListData,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(MAILING_LISTS_ENABLED=True, MAILING_LIST_DOMAIN="example.com")
class TestMailingListListView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_get_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(reverse("core:mailing_list_list"))

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_403_FORBIDDEN
        )

    @override_settings(MAILING_LISTS_ENABLED=False)
    def test_get_mailingListsDisabled_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("core:mailing_list_list"))

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_403_FORBIDDEN
        )

    def test_get_default_returnsCorrectList(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(
                    name="list_A",
                    display_name="List A",
                    confirmed_recipients=["1", "2", "3"],
                    unconfirmed_recipients=["4", "5"],
                    description="description A",
                    advertised=True,
                    moderated=True,
                    held_messages=[
                        MockHeldMessageData(request_id=request_id)
                        for request_id in range(3)
                    ],
                ),
                MockMailingListData(
                    name="list_B",
                    confirmed_recipients=["6", "7"],
                    unconfirmed_recipients=[],
                    advertised=False,
                ),
            ],
        )

        response = self.client.get(reverse("core:mailing_list_list"))

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )

        response_content = response.json()
        self.assertEqual(
            [
                {
                    "name": "list_A@example.com",
                    "display_name": "List A",
                    "nb_recipients": 5,
                    "nb_held_messages": 3,
                    "description": "description A",
                    "advertised": True,
                    "moderated": True,
                },
                {
                    "name": "list_B@example.com",
                    "display_name": "List_b",
                    "nb_recipients": 2,
                    "nb_held_messages": 0,
                    "description": "",
                    "advertised": False,
                    "moderated": False,
                },
            ],
            response_content,
        )

    def test_get_someListsHaveHeldMessages_listsWithHeldMessagesComeFirst(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(name="list_A"),
                MockMailingListData(
                    name="list_C",
                    held_messages=[MockHeldMessageData(request_id=0)],
                ),
                MockMailingListData(name="list_B"),
                MockMailingListData(
                    name="list_D",
                    held_messages=[MockHeldMessageData(request_id=1)],
                ),
            ],
        )

        response = self.client.get(reverse("core:mailing_list_list"))

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )
        self.assertEqual(
            [
                "list_C@example.com",
                "list_D@example.com",
                "list_A@example.com",
                "list_B@example.com",
            ],
            [mailing_list["name"] for mailing_list in response.json()],
        )
