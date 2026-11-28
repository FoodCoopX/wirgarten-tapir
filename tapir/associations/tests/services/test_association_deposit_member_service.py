import datetime
from decimal import Decimal
from unittest.mock import Mock, patch

from django.core.exceptions import ValidationError

from tapir.associations.models import AssociationMembership
from tapir.associations.services.association_deposit_member_service import (
    AssociationDepositMemberService,
)
from tapir.associations.services.association_deposit_payment_creator import (
    AssociationDepositPaymentCreator,
)
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest, mock_timezone


class TestAssociationDepositMemberService(TapirUnitTest):
    def setUp(self):
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(2026, 11, 5, 12))
        self.member = MemberFactory.build()
        self.cache = {}
        for key, value in (
            (ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION),
            (ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, True),
            (ParameterKeys.ASSOCIATION_DEPOSIT_MINIMUM, Decimal("200")),
            (ParameterKeys.ASSOCIATION_DEPOSIT_INCREMENT, Decimal("50")),
        ):
            mock_parameter_value(cache=self.cache, key=key, value=value)

    @patch.object(AssociationMembership.objects, "filter")
    @patch.object(AssociationDepositMemberService, "get_amount")
    @patch.object(AssociationDepositPaymentCreator, "validate_payment")
    def test_validateIncrease_default_validatesAndReturnsDifference(
        self, mock_validate_payment: Mock, mock_get_amount: Mock, mock_filter: Mock
    ):
        mock_get_amount.return_value = Decimal("200")
        mock_filter.return_value.active_at.return_value.exists.return_value = True

        result = AssociationDepositMemberService.validate_increase(
            member=self.member, total_amount=Decimal("250"), cache=self.cache
        )

        self.assertEqual(Decimal("50"), result)
        mock_get_amount.assert_called_once_with(self.member)
        mock_filter.assert_called_once_with(member=self.member)
        mock_validate_payment.assert_called_once_with(
            member=self.member, amount=Decimal("50"), cache=self.cache
        )

    @patch.object(AssociationMembership.objects, "filter")
    @patch.object(AssociationDepositMemberService, "get_amount")
    def test_validateIncrease_missingOrNonIncreasingDeposit_raisesError(
        self, mock_get_amount: Mock, mock_filter: Mock
    ):
        mock_filter.return_value.active_at.return_value.exists.return_value = True
        for current, total in (("200", "200"), ("200", "150"), ("0", "250")):
            with self.subTest(current=current, total=total):
                mock_get_amount.return_value = Decimal(current)
                with self.assertRaisesMessage(ValidationError, "nur erhöht"):
                    AssociationDepositMemberService.validate_increase(
                        member=self.member,
                        total_amount=Decimal(total),
                        cache=self.cache,
                    )

    @patch.object(AssociationMembership.objects, "filter")
    def test_validateIncrease_inactiveMembership_raisesError(self, mock_filter: Mock):
        mock_filter.return_value.active_at.return_value.exists.return_value = False
        with self.assertRaisesMessage(ValidationError, "aktive Vereinsmitgliedschaft"):
            AssociationDepositMemberService.validate_increase(
                member=self.member, total_amount=Decimal("250"), cache=self.cache
            )

    def test_validateIncrease_disabledFeature_raisesError(self):
        mock_parameter_value(
            cache=self.cache, key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=False
        )
        with self.assertRaisesMessage(ValidationError, "nicht aktiviert"):
            AssociationDepositMemberService.validate_increase(
                member=self.member, total_amount=Decimal("250"), cache=self.cache
            )
