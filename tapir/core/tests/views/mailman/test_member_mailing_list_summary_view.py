from unittest.mock import MagicMock, patch

from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.core.services.former_member_address_provider import (
    FormerMemberAddressProvider,
)
from tapir.core.tests.mailman_test_helper import MailmanTestHelper, MockMailingListData
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(
    FormerMemberAddressProvider,
    "is_former_member_address",
    autospec=True,
    return_value=False,
)
@override_settings(MAILING_LISTS_ENABLED=True, MAILING_LIST_DOMAIN="example.com")
class TestMemberMailingListSummaryView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_get_memberGetsOwnData_returnsSummary(self, _: MagicMock):
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)
        MailmanTestHelper.mock_domain(
            test=self,
            mailing_list_datas=[
                MockMailingListData(name="advertised", advertised=True),
                MockMailingListData(name="hidden"),
                MockMailingListData(
                    name="subscribed", confirmed_recipients=[member.email]
                ),
                MockMailingListData(
                    name="invited", unconfirmed_recipients=[member.email]
                ),
            ],
        )

        response = self._get(member=member)

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(
            {
                "belongs_to_former_member": False,
                "nb_available_lists": 3,
                "subscribed_lists": [
                    {
                        "name": "subscribed@example.com",
                        "display_name": "Subscribed",
                        "advertised": False,
                    }
                ],
                "invitations": [
                    {
                        "name": "invited@example.com",
                        "display_name": "Invited",
                        "advertised": False,
                    }
                ],
            },
            response.json(),
        )

    def test_get_memberGetsOtherMemberData_returns403(self, _: MagicMock):
        self.client.force_login(MemberFactory.create(is_superuser=False))
        MailmanTestHelper.mock_domain(test=self, mailing_list_datas=[])

        response = self._get(member=MemberFactory.create(is_superuser=False))

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_adminGetsOtherMemberData_returns200(self, _: MagicMock):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        MailmanTestHelper.mock_domain(test=self, mailing_list_datas=[])

        response = self._get(member=MemberFactory.create(is_superuser=False))

        self.assertStatusCode(response, status.HTTP_200_OK)

    @override_settings(MAILING_LISTS_ENABLED=False)
    def test_get_mailingListsAreDisabled_returns403(self, _: MagicMock):
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)

        response = self._get(member=member)

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def _get(self, member: Member):
        return self.client.get(
            f"{reverse('core:member_mailing_list_summary')}?member_id={member.id}"
        )
