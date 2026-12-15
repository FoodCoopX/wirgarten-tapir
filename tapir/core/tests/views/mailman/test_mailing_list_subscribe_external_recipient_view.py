from unittest.mock import MagicMock, Mock, patch

from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.core.services.mailman.mailing_list_provider import MailingListProvider
from tapir.core.services.former_member_address_provider import (
    FormerMemberAddressProvider,
)
from tapir.core.tests.mailman_test_helper import MailmanTestHelper, MockMailingListData
from tapir.mail.models import ExternalRecipient
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(MAILING_LISTS_ENABLED=True, MAILING_LIST_DOMAIN="example.com")
class TestMailingListSubscribeExternalRecipientView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_post_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        domain = MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(name="list_a"),
                MockMailingListData(name="list_b"),
            ],
        )

        post_data = {
            "list_name": "list_b@example.com",
            "address": "external@example.com",
            "first_name": "Erika",
        }
        response = self.client.post(
            reverse("core:mailing_list_subscribe_external"), data=post_data
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_403_FORBIDDEN
        )
        for mailing_list in domain.lists:
            mailing_list.subscribe.assert_not_called()

    @override_settings(MAILING_LISTS_ENABLED=False)
    def test_post_mailingListsDisabled_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        domain = MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(name="list_a"),
                MockMailingListData(name="list_b"),
            ],
        )

        post_data = {
            "list_name": "list_b@example.com",
            "address": "external@example.com",
            "first_name": "Erika",
        }
        response = self.client.post(
            reverse("core:mailing_list_subscribe_external"), data=post_data
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_403_FORBIDDEN
        )
        for mailing_list in domain.lists:
            mailing_list.subscribe.assert_not_called()

    def test_post_mailingListDoesntExist_returns404(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        domain = MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(name="list_a"),
                MockMailingListData(name="list_b"),
            ],
        )

        post_data = {
            "list_name": "list_c@example.com",
            "address": "external@example.com",
            "first_name": "Erika",
        }
        response = self.client.post(
            reverse("core:mailing_list_subscribe_external"), data=post_data
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_404_NOT_FOUND
        )
        for mailing_list in domain.lists:
            mailing_list.subscribe.assert_not_called()

    def test_post_default_callsSubscribe(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(name="list_a"),
                MockMailingListData(name="list_b"),
            ],
        )

        post_data = {
            "list_name": "list_b@example.com",
            "address": "external@example.com",
            "first_name": "Erika",
        }
        response = self.client.post(
            reverse("core:mailing_list_subscribe_external"), data=post_data
        )

        self.assertStatusCode(
            response=response, expected_status_code=status.HTTP_200_OK
        )
        mailing_list_b: Mock = MailingListProvider.get_list_by_name_or_404(
            list_name="list_b@example.com", cache={}
        )
        mailing_list_b.subscribe.assert_called_once_with(
            address="external@example.com", invitation=True
        )
        mailing_list_a: Mock = MailingListProvider.get_list_by_name_or_404(
            list_name="list_a@example.com", cache={}
        )
        mailing_list_a.subscribe.assert_not_called()

    @patch.object(
        FormerMemberAddressProvider,
        "is_former_member_address",
        autospec=True,
        return_value=True,
    )
    def test_post_addressBelongsToAFormerMember_returns400(
        self, mock_is_former_member_address: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        mailing_list = MailmanTestHelper.mock_domain(
            test=self, mailing_list_datas=[MockMailingListData(name="list")]
        ).lists[0]

        response = self.client.post(
            reverse("core:mailing_list_subscribe_external"),
            data={
                "list_name": "list@example.com",
                "address": " Former@Example.com ",
                "first_name": "Erika",
            },
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            [
                "Diese Adresse gehört zu einem ehemaligen Mitglied und kann keiner Mailing-Liste beitreten"
            ],
            response.json(),
        )
        mailing_list.subscribe.assert_not_called()
        self.assertFalse(ExternalRecipient.objects.exists())
        self.assertEqual(
            "former@example.com",
            mock_is_former_member_address.call_args.kwargs["address"],
        )

    def test_post_newAddress_createsExternalRecipient(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        MailmanTestHelper.mock_domain(
            test=self, mailing_list_datas=[MockMailingListData(name="list")]
        )

        response = self.client.post(
            reverse("core:mailing_list_subscribe_external"),
            data={
                "list_name": "list@example.com",
                "address": " External@Example.com ",
                "first_name": "Erika",
            },
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        external_recipient = ExternalRecipient.objects.get()
        self.assertEqual("external@example.com", external_recipient.email)
        self.assertEqual("Erika", external_recipient.first_name)

    def test_post_externalRecipientAlreadyExists_keepsExistingRecipient(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        MailmanTestHelper.mock_domain(
            test=self, mailing_list_datas=[MockMailingListData(name="list")]
        )
        ExternalRecipient.objects.create(email="external@example.com", first_name="Max")

        response = self.client.post(
            reverse("core:mailing_list_subscribe_external"),
            data={
                "list_name": "list@example.com",
                "address": "external@example.com",
                "first_name": "Erika",
            },
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        external_recipient = ExternalRecipient.objects.get()
        self.assertEqual("Max", external_recipient.first_name)

    @patch.object(
        FormerMemberAddressProvider,
        "is_former_member_address",
        autospec=True,
        return_value=False,
    )
    def test_post_addressIsMemberMainAddress_doesntCreateExternalRecipient(
        self, _: MagicMock
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        mailing_list = MailmanTestHelper.mock_domain(
            test=self, mailing_list_datas=[MockMailingListData(name="list")]
        ).lists[0]
        MemberFactory.create(email="member@example.com")

        response = self.client.post(
            reverse("core:mailing_list_subscribe_external"),
            data={
                "list_name": "list@example.com",
                "address": "member@example.com",
                "first_name": "Erika",
            },
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertFalse(ExternalRecipient.objects.exists())
        mailing_list.subscribe.assert_called_once_with(
            address="member@example.com", invitation=True
        )

    def test_post_subscribeFails_doesntCreateExternalRecipient(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        mailing_list = MailmanTestHelper.mock_domain(
            test=self, mailing_list_datas=[MockMailingListData(name="list")]
        ).lists[0]
        mailing_list.subscribe.side_effect = ValueError("Mailman failed")

        with self.assertRaisesMessage(ValueError, "Mailman failed"):
            self.client.post(
                reverse("core:mailing_list_subscribe_external"),
                data={
                    "list_name": "list@example.com",
                    "address": "external@example.com",
                    "first_name": "Erika",
                },
            )

        self.assertFalse(ExternalRecipient.objects.exists())
