from unittest.mock import MagicMock, patch

from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.core.services.subscription_management_token_signer import (
    SubscriptionManagementTokenSigner,
)
from tapir.core.tests.mailman_test_helper import MailmanTestHelper, MockMailingListData
from tapir.mail.models import ExternalRecipient
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(MAILING_LISTS_ENABLED=True, MAILING_LIST_DOMAIN="example.com")
@patch.object(
    SubscriptionManagementTokenSigner,
    "get_address",
    autospec=True,
    return_value="address@example.com",
)
class TestSubscriptionManagementMailingListDataApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_get_tokenIsInvalid_returns403(self, mock_get_address: MagicMock):
        mock_get_address.return_value = None

        response = self._get()

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    @override_settings(MAILING_LISTS_ENABLED=False)
    def test_get_mailingListsAreDisabled_returns403(self, _: MagicMock):
        response = self._get()

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_default_returnsTheListsOfTheAddress(self, _: MagicMock):
        MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(
                    name="subscribed",
                    confirmed_recipients=["address@example.com"],
                    description="Description",
                ),
                MockMailingListData(name="hidden"),
            ],
        )

        response = self._get()

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(
            {
                "belongs_to_former_member": False,
                "available_lists": [
                    {
                        "name": "subscribed@example.com",
                        "display_name": "Subscribed",
                        "advertised": False,
                        "moderated": False,
                        "description": "Description",
                    }
                ],
                "subscribed_lists": ["subscribed@example.com"],
                "waiting_for_confirmation_lists": [],
            },
            response.json(),
        )

    def test_get_addressCannotSubscribe_hidesTheAdvertisedListsItIsNotOn(
        self, _: MagicMock
    ):
        MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(name="advertised", advertised=True)
            ],
        )

        response = self._get()

        self.assertEqual([], response.json()["available_lists"])

    def test_get_addressIsAnExternalRecipient_showsTheAdvertisedLists(
        self, _: MagicMock
    ):
        ExternalRecipient.objects.create(email="address@example.com", first_name="E")
        MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(name="advertised", advertised=True)
            ],
        )

        response = self._get()

        self.assertEqual(
            ["advertised@example.com"],
            [
                mailing_list["name"]
                for mailing_list in response.json()["available_lists"]
            ],
        )

    def _get(self):
        return self.client.get(
            reverse("core:subscription_management_mailing_list_data")
            + "?token=the_token"
        )
