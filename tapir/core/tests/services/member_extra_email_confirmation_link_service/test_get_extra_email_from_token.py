from unittest.mock import MagicMock, patch

from tapir.core.services.member_extra_email_confirmation_link_service import (
    MemberExtraEmailConfirmationLinkService,
)
from tapir.wirgarten.tests.factories import MemberExtraEmailFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestGetExtraEmailFromToken(TapirIntegrationTest):
    def setUp(self):
        super().setUp()
        self.extra_email = MemberExtraEmailFactory.create()

    def test_getExtraEmailFromToken_default_returnsTheExtraEmail(self):
        token = MemberExtraEmailConfirmationLinkService.build_token(self.extra_email)

        self.assertEqual(
            self.extra_email,
            MemberExtraEmailConfirmationLinkService.get_extra_email_from_token(token),
        )

    @patch("django.core.signing.time.time", autospec=True)
    def test_getExtraEmailFromToken_linkIsOlderThanTheValidity_returnsTheExtraEmail(
        self, mock_time: MagicMock
    ):
        mock_time.return_value = 1_800_000_000
        token = MemberExtraEmailConfirmationLinkService.build_token(self.extra_email)
        mock_time.return_value = 1_800_000_000 + 8 * 24 * 60 * 60

        self.assertEqual(
            self.extra_email,
            MemberExtraEmailConfirmationLinkService.get_extra_email_from_token(token),
        )

    def test_getExtraEmailFromToken_tokenWasChanged_returnsNone(self):
        token = MemberExtraEmailConfirmationLinkService.build_token(self.extra_email)
        other_extra_email = MemberExtraEmailFactory.create()
        changed_token = token.replace(self.extra_email.id, other_extra_email.id, 1)

        self.assertIsNone(
            MemberExtraEmailConfirmationLinkService.get_extra_email_from_token(
                changed_token
            )
        )

    def test_getExtraEmailFromToken_extraEmailWasDeleted_returnsNone(self):
        token = MemberExtraEmailConfirmationLinkService.build_token(self.extra_email)
        self.extra_email.delete()

        self.assertIsNone(
            MemberExtraEmailConfirmationLinkService.get_extra_email_from_token(token)
        )
