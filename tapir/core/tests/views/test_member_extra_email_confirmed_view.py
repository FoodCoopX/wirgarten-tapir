from unittest.mock import MagicMock, patch

from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from tapir.configuration.models import TapirParameter
from tapir.core.services.member_extra_email_confirmation_link_service import (
    MemberExtraEmailConfirmationLinkService,
)
from tapir.wirgarten.models import MemberExtraEmail
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberExtraEmailFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestMemberExtraEmailConfirmedView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        TapirParameter.objects.filter(
            key=ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES
        ).update(value=True)

    def setUp(self):
        super().setUp()
        self.extra_email = MemberExtraEmailFactory.create(confirmed_on=timezone.now())

    def test_get_default_showsTheConfirmedPage(self):
        response = self.client.get(self._build_url(extra_email=self.extra_email))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTemplateUsed(response, "core/member_extra_email_confirmed.html")

    @patch.object(
        MemberExtraEmailConfirmationLinkService,
        "is_token_expired",
        autospec=True,
        return_value=True,
    )
    def test_get_linkIsExpired_showsTheExpiredPageWithTheManagementLinkRequest(
        self, _: MagicMock
    ):
        response = self.client.get(self._build_url(extra_email=self.extra_email))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTemplateUsed(
            response, "core/member_extra_email_confirmation_link_expired.html"
        )
        self.assertContains(
            response, reverse("core:subscription_management_link_request")
        )

    def test_get_featureIsDisabled_returns403(self):
        TapirParameter.objects.filter(
            key=ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES
        ).update(value=False)

        response = self.client.get(self._build_url(extra_email=self.extra_email))

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_extraIsUnconfirmed_redirectsToTheConfirmationPage(self):
        extra_email = MemberExtraEmailFactory.create(confirmed_on=None)
        token = MemberExtraEmailConfirmationLinkService.build_token(extra_email)

        response = self.client.get(
            reverse("core:member_extra_email_confirmed", kwargs={"token": token})
        )

        self.assertRedirects(
            response,
            expected_url=reverse(
                "core:member_extra_email_confirm", kwargs={"token": token}
            ),
        )

    def test_get_tokenIsInvalid_returns404(self):
        response = self.client.get(
            reverse(
                "core:member_extra_email_confirmed",
                kwargs={"token": f"{self.extra_email.id}:invalid:signature"},
            )
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    @staticmethod
    def _build_url(extra_email: MemberExtraEmail) -> str:
        return reverse(
            "core:member_extra_email_confirmed",
            kwargs={
                "token": MemberExtraEmailConfirmationLinkService.build_token(
                    extra_email
                )
            },
        )
