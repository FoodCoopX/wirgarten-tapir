from unittest.mock import MagicMock, patch

from tapir.mail.tests.factories import StaticSegmentRecipientFactory

from tapir.payments.services.mandate_reference_provider import MandateReferenceProvider
from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.wirgarten.tests.factories import MandateReferenceFactory, MemberFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    MandateReferenceProvider, "get_mandate_ref", autospec=True, return_value=None
)
class TestGetMandateReference(TapirUnitTest):
    def test_getMandateReference_recipientIsNotAMember_returnsEmptyString(
        self, mock_get_mandate_ref: MagicMock
    ):
        result = MemberPaymentMailTokenService.get_mandate_reference(
            recipient=StaticSegmentRecipientFactory.build(), cache={}
        )

        self.assertEqual("", result)
        mock_get_mandate_ref.assert_not_called()

    def test_getMandateReference_memberWithoutMandateReference_returnsEmptyString(
        self, _: MagicMock
    ):
        result = MemberPaymentMailTokenService.get_mandate_reference(
            recipient=MemberFactory.build(), cache={}
        )

        self.assertEqual("", result)

    def test_getMandateReference_memberWithMandateReference_returnsReference(
        self, mock_get_mandate_ref: MagicMock
    ):
        member = MemberFactory.build()
        cache = {}
        mock_get_mandate_ref.return_value = MandateReferenceFactory.build(
            member=member, ref="TEST-REF-123"
        )

        result = MemberPaymentMailTokenService.get_mandate_reference(
            recipient=member, cache=cache
        )

        self.assertEqual("TEST-REF-123", result)
        mock_get_mandate_ref.assert_called_once_with(member=member, cache=cache)
