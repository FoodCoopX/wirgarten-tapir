import datetime
from unittest.mock import patch

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from tapir.configuration.models import TapirParameter
from tapir.core.services.internal_recipient_manager import InternalRecipientManager
from tapir.mail.models import MailCategory
from tapir.wirgarten.models import MemberExtraEmail
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestMemberExtraEmailApiViewGet(TapirIntegrationTest):
    maxDiff = 3000

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        TapirParameter.objects.filter(
            key=ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES
        ).update(value=True)

    def test_get_featureIsDisabled_returns400(self):
        self.client.force_login(MemberFactory.create())
        TapirParameter.objects.filter(
            key=ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES
        ).update(value=False)

        response = self.client.get(reverse("core:member_extra_emails"))

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)

    @override_settings(MAILING_LISTS_ENABLED=False)
    def test_get_default_returnsCorrectData(self):
        member = MemberFactory.create()
        self.client.force_login(member)

        now = timezone.now()
        confirmed = MemberExtraEmail.objects.create(
            email="confirmed@example.com",
            member=member,
            confirmed_on=now,
            first_name="confirmed_first_name",
            last_name="confirmed_last_name",
        )
        unconfirmed = MemberExtraEmail.objects.create(
            email="unconfirmed@example.com",
            member=member,
            confirmed_on=None,
            first_name="unconfirmed_first_name",
            last_name="unconfirmed_last_name",
            receives_direct_mails=False,
        )
        TapirParameter.objects.filter(
            key=ParameterKeys.EXPLANATION_TEXT_EXTRA_MAIL_ADDRESSES
        ).update(value="test text")

        url = reverse("core:member_extra_emails")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, status.HTTP_200_OK)
        response_content = response.json()

        # depending on the testing machines locale, the "confirmed_on" field may be serialized with a different timezone
        # so we first check the equality of the deserialized datetime.
        actual_datetime = datetime.datetime.fromisoformat(
            response_content["extra_mails"][0]["confirmed_on"]
        )
        self.assertEqual(now, actual_datetime)

        self.assertEqual(
            {
                "extra_mails": [
                    {
                        "id": confirmed.id,
                        "member": member.id,
                        "email": "confirmed@example.com",
                        "confirmed_on": response_content["extra_mails"][0][
                            "confirmed_on"
                        ],
                        "first_name": "confirmed_first_name",
                        "last_name": "confirmed_last_name",
                        "receives_direct_mails": True,
                    },
                    {
                        "id": unconfirmed.id,
                        "member": member.id,
                        "email": "unconfirmed@example.com",
                        "confirmed_on": None,
                        "first_name": "unconfirmed_first_name",
                        "last_name": "unconfirmed_last_name",
                        "receives_direct_mails": False,
                    },
                ],
                "explanation_text": "test text",
                "confirmation_link_validity_days": 7,
                "management_link_validity_hours": 72,
                "has_mail_categories": False,
                "mailing_lists_enabled": False,
                "receives_direct_mails_by_default": True,
            },
            response_content,
        )

    def test_get_adminGetsDataFromAnotherMember_returns200(self):
        admin = MemberFactory.create(is_superuser=True)
        self.client.force_login(admin)
        other_member = MemberFactory.create()

        url = reverse("core:member_extra_emails")
        url = f"{url}?member_id={other_member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, status.HTTP_200_OK)

    def test_get_normalMemberGetsDataFromAnotherMember_returns403(self):
        user = MemberFactory.create(is_superuser=False)
        self.client.force_login(user)
        other_member = MemberFactory.create()

        url = reverse("core:member_extra_emails")
        url = f"{url}?member_id={other_member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    @patch.object(InternalRecipientManager, "get_categories_for_member")
    def test_get_memberHasMailCategories_returnsHasMailCategoriesTrue(
        self, mock_get_categories_for_member
    ):
        member = MemberFactory.create()
        self.client.force_login(member)
        mock_get_categories_for_member.return_value = [MailCategory(name="category")]

        url = reverse("core:member_extra_emails")
        response = self.client.get(f"{url}?member_id={member.id}")

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTrue(response.json()["has_mail_categories"])
        mock_get_categories_for_member.assert_called_once_with(member=member)

    @override_settings(MAILING_LISTS_ENABLED=True)
    def test_get_mailingListsEnabled_returnsMailingListsEnabledTrue(self):
        member = MemberFactory.create()
        self.client.force_login(member)

        url = reverse("core:member_extra_emails")
        response = self.client.get(f"{url}?member_id={member.id}")

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTrue(response.json()["mailing_lists_enabled"])

    def test_get_directMailsNotPreselected_returnsReceivesDirectMailsByDefaultFalse(
        self,
    ):
        member = MemberFactory.create()
        self.client.force_login(member)
        TapirParameter.objects.filter(
            key=ParameterKeys.EXTRA_MAIL_ADDRESSES_RECEIVE_DIRECT_MAILS_BY_DEFAULT
        ).update(value=False)

        url = reverse("core:member_extra_emails")
        response = self.client.get(f"{url}?member_id={member.id}")

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertFalse(response.json()["receives_direct_mails_by_default"])
