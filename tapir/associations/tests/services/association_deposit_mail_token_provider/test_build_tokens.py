from decimal import Decimal
from unittest.mock import MagicMock, patch

from tapir.associations.mail_tokens import ASSOCIATION_DEPOSIT_AGREED_AMOUNT_TOKEN
from tapir.associations.services.association_deposit_mail_token_provider import (
    AssociationDepositMailTokenProvider,
)
from tapir.associations.services.association_deposit_member_service import (
    AssociationDepositMemberService,
)
from tapir.core.config import LEGAL_STATUS_ASSOCIATION, LEGAL_STATUS_COOPERATIVE
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(AssociationDepositMemberService, "get_amount", autospec=True)
class TestBuildTokens(TapirUnitTest):
    def setUp(self):
        super().setUp()
        self.member = MemberFactory.build()
        self.cache = {}
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS,
            value=LEGAL_STATUS_ASSOCIATION,
        )

    def test_buildTokens_default_formatsAgreedTotal(self, mock_get_amount: MagicMock):
        mock_get_amount.return_value = Decimal("250")

        tokens = AssociationDepositMailTokenProvider.build_tokens(
            member=self.member, cache=self.cache
        )

        self.assertEqual({ASSOCIATION_DEPOSIT_AGREED_AMOUNT_TOKEN: "250,00"}, tokens)
        mock_get_amount.assert_called_once_with(member=self.member)

    def test_buildTokens_noAgreedAmount_returnsEmptyValue(
        self, mock_get_amount: MagicMock
    ):
        mock_get_amount.return_value = Decimal("0")

        tokens = AssociationDepositMailTokenProvider.build_tokens(
            member=self.member, cache=self.cache
        )

        self.assertEqual({ASSOCIATION_DEPOSIT_AGREED_AMOUNT_TOKEN: ""}, tokens)

    def test_buildTokens_cooperative_doesNotReadAssociationBalance(
        self, mock_get_amount: MagicMock
    ):
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS,
            value=LEGAL_STATUS_COOPERATIVE,
        )

        tokens = AssociationDepositMailTokenProvider.build_tokens(
            member=self.member, cache=self.cache
        )

        self.assertEqual({ASSOCIATION_DEPOSIT_AGREED_AMOUNT_TOKEN: ""}, tokens)
        mock_get_amount.assert_not_called()
