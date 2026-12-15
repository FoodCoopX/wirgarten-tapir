from unittest.mock import MagicMock, Mock, patch

from tapir.core.services.mailman.mailing_list_subscription_checker import (
    MailingListSubscriptionChecker,
)
from tapir.core.services.mailman.tapir_mailman_client import TapirMailmanClient
from tapir.core.tests.mailman_test_helper import MailmanTestHelper
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(TapirMailmanClient, "get_client", autospec=True)
class TestGetSubscribedListIds(TapirUnitTest):
    ADDRESS = "address@example.com"

    def test_getSubscribedListIds_addressUnknownToMailman_returnsEmptySet(
        self, mock_get_client: MagicMock
    ):
        mock_get_client.return_value.get_address.side_effect = (
            MailmanTestHelper.build_not_found_error()
        )

        result = MailingListSubscriptionChecker.get_subscribed_list_ids(
            email=self.ADDRESS, cache={}
        )

        self.assertEqual(set(), result)

    def test_getSubscribedListIds_addressHasNoUser_returnsEmptySet(
        self, mock_get_client: MagicMock
    ):
        mock_get_client.return_value.get_address.return_value = Mock(user=None)

        result = MailingListSubscriptionChecker.get_subscribed_list_ids(
            email=self.ADDRESS, cache={}
        )

        self.assertEqual(set(), result)

    def test_getSubscribedListIds_default_returnsListsWhereTheAddressIsAMember(
        self, mock_get_client: MagicMock
    ):
        mock_get_client.return_value.get_address.return_value = Mock(
            user=Mock(
                subscriptions=[
                    Mock(
                        email=self.ADDRESS, list_id="member.example.com", role="member"
                    ),
                    Mock(email=self.ADDRESS, list_id="owner.example.com", role="owner"),
                    Mock(
                        email="other@example.com",
                        list_id="other-address.example.com",
                        role="member",
                    ),
                ]
            )
        )

        result = MailingListSubscriptionChecker.get_subscribed_list_ids(
            email="Address@Example.com", cache={}
        )

        self.assertEqual({"member.example.com"}, result)
