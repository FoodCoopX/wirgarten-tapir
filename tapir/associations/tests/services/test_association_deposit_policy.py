from copy import deepcopy
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.core.exceptions import ValidationError

from tapir.associations.models import AssociationDepositPaymentOption
from tapir.associations.services.association_deposit_amount_validator import (
    AssociationDepositAmountValidator,
)
from tapir.associations.services.association_deposit_policy import (
    AssociationDepositPolicy,
)
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestAssociationDepositPolicy(TapirUnitTest):
    def setUp(self):
        super().setUp()
        self.cache = {}
        for key, value in (
            (ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION),
            (ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, True),
            (ParameterKeys.ASSOCIATION_DEPOSIT_MINIMUM, Decimal("200")),
            (ParameterKeys.ASSOCIATION_DEPOSIT_INCREMENT, Decimal("50")),
            (ParameterKeys.ASSOCIATION_DEPOSIT_SUPPORTING_MEMBERS_MUST_DEPOSIT, False),
            (ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_LARGER_SIGNUP, False),
            (ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_SIGNUP_WITHOUT_DEPOSIT, False),
        ):
            mock_parameter_value(cache=self.cache, key=key, value=value)

    def test_isDepositRequired_featureAndParticipation_respectsExemptions(self):
        for enabled, has_products, supporting_required, expected in (
            (False, True, True, False),
            (True, False, False, False),
            (True, False, True, True),
            (True, True, False, True),
        ):
            with self.subTest(
                enabled=enabled,
                has_products=has_products,
                supporting_required=supporting_required,
            ):
                cache = deepcopy(self.cache)
                mock_parameter_value(
                    cache=cache,
                    key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED,
                    value=enabled,
                )
                mock_parameter_value(
                    cache=cache,
                    key=ParameterKeys.ASSOCIATION_DEPOSIT_SUPPORTING_MEMBERS_MUST_DEPOSIT,
                    value=supporting_required,
                )

                self.assertEqual(
                    expected,
                    AssociationDepositPolicy.is_deposit_required(
                        has_products=has_products, cache=cache
                    ),
                )

    @patch.object(
        AssociationDepositAmountValidator,
        "validate_regular_deposit_amount",
        autospec=True,
    )
    def test_validateRegistrationSelection_default_usesAmountValidator(
        self, mock_validate_regular_deposit_amount: MagicMock
    ):
        AssociationDepositPolicy.validate_registration_selection(
            amount=Decimal("200"),
            has_products=True,
            cache=self.cache,
            payment_option=AssociationDepositPaymentOption.ONCE,
        )

        mock_validate_regular_deposit_amount.assert_called_once_with(
            amount=Decimal("200"), cache=self.cache
        )

    def test_validateRegistrationSelection_largerDepositDisabled_raisesError(self):
        with self.assertRaisesMessage(
            ValidationError, "Bei der Anmeldung ist nur die Mindesteinlage erlaubt."
        ):
            AssociationDepositPolicy.validate_registration_selection(
                amount=Decimal("250"),
                has_products=True,
                cache=self.cache,
                payment_option=AssociationDepositPaymentOption.ONCE,
            )

    def test_validateRegistrationSelection_largerDepositEnabled_acceptsAmount(self):
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_LARGER_SIGNUP,
            value=True,
        )

        AssociationDepositPolicy.validate_registration_selection(
            amount=Decimal("250"),
            has_products=True,
            cache=self.cache,
            payment_option=AssociationDepositPaymentOption.ONCE,
        )

    @patch.object(
        AssociationDepositAmountValidator,
        "validate_regular_deposit_amount",
        autospec=True,
    )
    def test_validateRegistrationSelection_individualAgreement_doesNotValidateAnAmount(
        self, mock_validate_regular_deposit_amount: MagicMock
    ):
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_SIGNUP_WITHOUT_DEPOSIT,
            value=True,
        )

        AssociationDepositPolicy.validate_registration_selection(
            amount=Decimal("0"),
            has_products=True,
            cache=self.cache,
            payment_option=AssociationDepositPaymentOption.INDIVIDUAL_AGREEMENT,
        )

        mock_validate_regular_deposit_amount.assert_not_called()

    def test_validateRegistrationSelection_individualAgreementDisabled_raisesError(
        self,
    ):
        with self.assertRaisesMessage(
            ValidationError,
            "Anfragen für individuelle Einlagenvereinbarungen sind nicht aktiviert.",
        ):
            AssociationDepositPolicy.validate_registration_selection(
                amount=Decimal("0"),
                has_products=True,
                cache=self.cache,
                payment_option=AssociationDepositPaymentOption.INDIVIDUAL_AGREEMENT,
            )

    def test_validateRegistrationSelection_individualAgreementWithAmount_raisesError(
        self,
    ):
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_SIGNUP_WITHOUT_DEPOSIT,
            value=True,
        )
        with self.assertRaisesMessage(
            ValidationError,
            "Bei einer offenen Vereinbarung darf kein Einlagenbetrag angenommen werden.",
        ):
            AssociationDepositPolicy.validate_registration_selection(
                amount=Decimal("200"),
                has_products=True,
                cache=self.cache,
                payment_option=AssociationDepositPaymentOption.INDIVIDUAL_AGREEMENT,
            )

    @patch.object(
        AssociationDepositAmountValidator,
        "validate_regular_deposit_amount",
        autospec=True,
    )
    def test_validateRegistrationSelection_exemptSupportingMemberWithoutDeposit_skipsAmountValidation(
        self, mock_validate_regular_deposit_amount: MagicMock
    ):
        AssociationDepositPolicy.validate_registration_selection(
            amount=Decimal("0"),
            has_products=False,
            cache=self.cache,
            payment_option=AssociationDepositPaymentOption.ONCE,
        )

        mock_validate_regular_deposit_amount.assert_not_called()

    @patch.object(
        AssociationDepositAmountValidator,
        "validate_regular_deposit_amount",
        autospec=True,
    )
    def test_validateRegistrationSelection_voluntarySupportingDeposit_validatesAmount(
        self, mock_validate_regular_deposit_amount: MagicMock
    ):
        AssociationDepositPolicy.validate_registration_selection(
            amount=Decimal("200"),
            has_products=False,
            cache=self.cache,
            payment_option=AssociationDepositPaymentOption.ONCE,
        )

        mock_validate_regular_deposit_amount.assert_called_once_with(
            amount=Decimal("200"), cache=self.cache
        )
