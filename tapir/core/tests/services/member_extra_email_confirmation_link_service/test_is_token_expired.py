from unittest.mock import MagicMock, patch

from tapir.core.services.member_extra_email_confirmation_link_service import (
    MemberExtraEmailConfirmationLinkService,
)
from tapir.wirgarten.tests.factories import MemberExtraEmailFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch("django.core.signing.time.time", autospec=True)
class TestIsTokenExpired(TapirUnitTest):
    NOW = 1_800_000_000

    def test_isTokenExpired_tokenIsWithinTheValidity_returnsFalse(
        self, mock_time: MagicMock
    ):
        token = self._build_token_created_at(mock_time=mock_time)
        mock_time.return_value = self.NOW + 7 * 24 * 60 * 60

        self.assertFalse(
            MemberExtraEmailConfirmationLinkService.is_token_expired(token)
        )

    def test_isTokenExpired_tokenIsOlderThanTheValidity_returnsTrue(
        self, mock_time: MagicMock
    ):
        token = self._build_token_created_at(mock_time=mock_time)
        mock_time.return_value = self.NOW + 7 * 24 * 60 * 60 + 1

        self.assertTrue(MemberExtraEmailConfirmationLinkService.is_token_expired(token))

    @classmethod
    def _build_token_created_at(cls, mock_time: MagicMock) -> str:
        mock_time.return_value = cls.NOW
        extra_email = MemberExtraEmailFactory.build(id="extra_id")
        return MemberExtraEmailConfirmationLinkService.build_token(extra_email)
