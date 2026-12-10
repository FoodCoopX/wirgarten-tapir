from unittest.mock import MagicMock, patch

from django.test import override_settings

from tapir.core.services.former_member_address_provider import (
    FormerMemberAddressProvider,
)
from tapir.core.services.mailman.mailing_list_self_service import (
    MailingListSelfService,
)
from tapir.core.tests.mailman_test_helper import MailmanTestHelper, MockMailingListData
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    FormerMemberAddressProvider,
    "is_former_member_address",
    autospec=True,
    return_value=False,
)
@override_settings(MAILING_LIST_DOMAIN="example.com")
class TestBuildSummary(TapirUnitTest):
    ADDRESS = "address@example.com"

    def setUp(self):
        MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(name="advertised", advertised=True),
                MockMailingListData(name="hidden"),
                MockMailingListData(
                    name="subscribed",
                    display_name="Subscribed list",
                    confirmed_recipients=[self.ADDRESS],
                ),
                MockMailingListData(
                    name="invited",
                    advertised=True,
                    unconfirmed_recipients=[self.ADDRESS],
                ),
            ],
        )

    def test_buildSummary_includeAdvertisedLists_countsAdvertisedSubscribedAndInvitedLists(
        self, _: MagicMock
    ):
        result = MailingListSelfService.build_summary(
            email=self.ADDRESS, include_advertised_lists=True, cache={}
        )

        self.assertEqual(
            {
                "belongs_to_former_member": False,
                "nb_available_lists": 3,
                "subscribed_lists": [
                    {
                        "name": "subscribed@example.com",
                        "display_name": "Subscribed list",
                        "advertised": False,
                    }
                ],
                "invitations": [
                    {
                        "name": "invited@example.com",
                        "display_name": "Invited",
                        "advertised": True,
                    }
                ],
            },
            result,
        )

    def test_buildSummary_excludeAdvertisedLists_countsOnlySubscribedAndInvitedLists(
        self, _: MagicMock
    ):
        result = MailingListSelfService.build_summary(
            email=self.ADDRESS, include_advertised_lists=False, cache={}
        )

        self.assertEqual(2, result["nb_available_lists"])

    def test_buildSummary_addressBelongsToAFormerMember_countsOnlySubscribedAndInvitedListsAndFlagsIt(
        self, mock_is_former_member_address: MagicMock
    ):
        mock_is_former_member_address.return_value = True

        result = MailingListSelfService.build_summary(
            email=self.ADDRESS, include_advertised_lists=True, cache={}
        )

        self.assertTrue(result["belongs_to_former_member"])
        self.assertEqual(2, result["nb_available_lists"])
