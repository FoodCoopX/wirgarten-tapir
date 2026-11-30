from unittest.mock import patch, Mock, MagicMock

from django.core.exceptions import ValidationError

from tapir.associations.services.association_deposit_policy import (
    AssociationDepositPolicy,
)
from tapir.bestell_wizard.services.bestell_wizard_order_validator import (
    BestellWizardOrderValidator,
)
from tapir.coop.services.personal_data_validator import PersonalDataValidator
from tapir.solidarity_contribution.services.solidarity_validator import (
    SolidarityValidator,
)
from tapir.subscriptions.services.tapir_order_builder import TapirOrderBuilder
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestValidateOrderAndUserData(TapirUnitTest):
    @patch.object(
        PersonalDataValidator, "validate_personal_data_new_member", autospec=True
    )
    def test_validateOrderAndUserData_sepaNotAllowed_raisesValidationError(
        self, mock_validate_personal_data_new_member: Mock
    ):
        data = {
            "personal_data": {
                "email": "test_mail",
                "phone_number": "test_phone_number",
                "iban": "test_iban",
                "account_owner": "test_account_owner",
            },
            "payment_rhythm": "test_payment_rhythm",
            "sepa_allowed": False,
        }
        cache = Mock()

        with self.assertRaisesMessage(ValidationError, "SEPA-Mandat muss erlaubt sein"):
            BestellWizardOrderValidator.validate_order_and_user_data_and_distribution_channels(
                validated_serializer_data=data, contract_start_date=Mock(), cache=cache
            )

        mock_validate_personal_data_new_member.assert_called_once_with(
            email="test_mail",
            phone_number="test_phone_number",
            iban="test_iban",
            account_owner="test_account_owner",
            cache=cache,
            check_waiting_list=True,
            payment_rhythm="test_payment_rhythm",
        )

    @patch.object(
        TapirOrderBuilder,
        "build_tapir_order_from_shopping_cart_serializer",
        autospec=True,
    )
    @patch.object(BestellWizardOrderValidator, "is_contract_required", autospec=True)
    @patch.object(
        PersonalDataValidator, "validate_personal_data_new_member", autospec=True
    )
    def test_validateOrderAndUserData_contractRequiredButNotAccepted_raisesValidationError(
        self,
        mock_validate_personal_data_new_member: Mock,
        mock_is_contract_required: Mock,
        mock_build_tapir_order_from_shopping_cart_serializer: Mock,
    ):
        data = {
            "personal_data": {
                "email": "test_mail",
                "phone_number": "test_phone_number",
                "iban": "test_iban",
                "account_owner": "test_account_owner",
            },
            "payment_rhythm": "test_payment_rhythm",
            "sepa_allowed": True,
            "contract_accepted": False,
            "shopping_cart_waiting_list": {},
            "growing_period_id": "test_period",
            "shopping_cart_order": {},
        }
        cache = Mock()
        mock_is_contract_required.return_value = True
        order = Mock()
        mock_build_tapir_order_from_shopping_cart_serializer.return_value = order

        with self.assertRaisesMessage(
            ValidationError, "Vertragsgrundsätze müssen akzeptiert sein"
        ):
            BestellWizardOrderValidator.validate_order_and_user_data_and_distribution_channels(
                validated_serializer_data=data, contract_start_date=Mock(), cache=cache
            )

        mock_validate_personal_data_new_member.assert_called_once_with(
            email="test_mail",
            phone_number="test_phone_number",
            iban="test_iban",
            account_owner="test_account_owner",
            cache=cache,
            check_waiting_list=True,
            payment_rhythm="test_payment_rhythm",
        )
        mock_is_contract_required.assert_called_once_with(order=order, cache=cache)

    @patch.object(
        BestellWizardOrderValidator, "validate_distribution_channels", autospec=True
    )
    @patch(
        "tapir.bestell_wizard.services.bestell_wizard_order_validator.legal_status_is_association",
        autospec=True,
    )
    @patch(
        "tapir.bestell_wizard.services.bestell_wizard_order_validator.legal_status_is_cooperative",
        autospec=True,
    )
    @patch.object(BestellWizardOrderValidator, "validate_order", autospec=True)
    @patch.object(BestellWizardOrderValidator, "is_contract_required", autospec=True)
    @patch.object(
        PersonalDataValidator, "validate_personal_data_new_member", autospec=True
    )
    def test_validateOrderAndUserData_contractNotRequiredAndNotAccepted_noErrorRaised(
        self,
        mock_validate_personal_data_new_member: Mock,
        mock_is_contract_required: Mock,
        mock_validate_order: Mock,
        mock_legal_status_is_cooperative: Mock,
        mock_legal_status_is_association: Mock,
        mock_validate_distribution_channels: Mock,
    ):
        pickup_location_ids = Mock()
        contract_start_date = Mock()
        distribution_channels = Mock()
        data = {
            "personal_data": {
                "email": "test_mail",
                "phone_number": "test_phone_number",
                "iban": "test_iban",
                "account_owner": "test_account_owner",
            },
            "payment_rhythm": "test_payment_rhythm",
            "sepa_allowed": True,
            "contract_accepted": False,
            "shopping_cart_waiting_list": {},
            "growing_period_id": "test_period",
            "shopping_cart_order": {},
            "solidarity_contribution": 0,
            "pickup_location_ids": pickup_location_ids,
            "distribution_channels": distribution_channels,
        }
        cache = Mock()
        mock_is_contract_required.return_value = False
        mock_legal_status_is_cooperative.return_value = False
        mock_legal_status_is_association.return_value = False

        BestellWizardOrderValidator.validate_order_and_user_data_and_distribution_channels(
            validated_serializer_data=data,
            contract_start_date=contract_start_date,
            cache=cache,
        )

        mock_validate_personal_data_new_member.assert_called_once_with(
            email="test_mail",
            phone_number="test_phone_number",
            iban="test_iban",
            account_owner="test_account_owner",
            cache=cache,
            check_waiting_list=True,
            payment_rhythm="test_payment_rhythm",
        )
        mock_is_contract_required.assert_called_once_with(order={}, cache=cache)
        mock_validate_order.assert_called_once_with(
            growing_period_id="test_period",
            pickup_location_ids=pickup_location_ids,
            contract_start_date=contract_start_date,
            waiting_list_shopping_cart={},
            order={},
            cache=cache,
        )
        mock_legal_status_is_cooperative.assert_called_once_with(cache=cache)
        mock_validate_distribution_channels.assert_called_once_with(
            distribution_channels, cache=cache
        )

    @patch.object(
        TapirOrderBuilder,
        "build_tapir_order_from_shopping_cart_serializer",
        autospec=True,
    )
    @patch.object(
        BestellWizardOrderValidator, "is_cancellation_policy_required", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "is_contract_required", autospec=True)
    @patch.object(
        PersonalDataValidator, "validate_personal_data_new_member", autospec=True
    )
    def test_validateOrderAndUserData_cancellationPolicyRequiredButNotAccepted_validationErrorRaised(
        self,
        mock_validate_personal_data_new_member: Mock,
        mock_is_contract_required: Mock,
        mock_is_cancellation_policy_required: Mock,
        mock_build_tapir_order_from_shopping_cart_serializer: Mock,
    ):
        contract_start_date = Mock()
        shopping_cart = Mock()
        order = Mock()
        data = {
            "personal_data": {
                "email": "test_mail",
                "phone_number": "test_phone_number",
                "iban": "test_iban",
                "account_owner": "test_account_owner",
            },
            "payment_rhythm": "test_payment_rhythm",
            "sepa_allowed": True,
            "shopping_cart_waiting_list": {},
            "growing_period_id": "test_period",
            "shopping_cart_order": shopping_cart,
            "cancellation_policy_read": False,
            "solidarity_contribution": 12,
        }
        cache = Mock()
        mock_is_contract_required.return_value = False
        mock_is_cancellation_policy_required.return_value = True
        mock_build_tapir_order_from_shopping_cart_serializer.return_value = order

        with self.assertRaisesMessage(
            ValidationError, "Die Widerrufsbelehrung muss akzeptiert sein"
        ):
            BestellWizardOrderValidator.validate_order_and_user_data_and_distribution_channels(
                validated_serializer_data=data,
                contract_start_date=contract_start_date,
                cache=cache,
            )

        mock_validate_personal_data_new_member.assert_called_once_with(
            email="test_mail",
            phone_number="test_phone_number",
            iban="test_iban",
            account_owner="test_account_owner",
            cache=cache,
            check_waiting_list=True,
            payment_rhythm="test_payment_rhythm",
        )
        mock_is_contract_required.assert_called_once_with(order=order, cache=cache)
        mock_build_tapir_order_from_shopping_cart_serializer.assert_called_once_with(
            shopping_cart=shopping_cart, cache=cache
        )
        mock_is_cancellation_policy_required.assert_called_once_with(
            order=order, solidarity_contribution=12
        )

    @patch.object(
        BestellWizardOrderValidator, "validate_distribution_channels", autospec=True
    )
    @patch(
        "tapir.bestell_wizard.services.bestell_wizard_order_validator.legal_status_is_association",
        autospec=True,
    )
    @patch(
        "tapir.bestell_wizard.services.bestell_wizard_order_validator.legal_status_is_cooperative",
        autospec=True,
    )
    @patch.object(BestellWizardOrderValidator, "validate_order", autospec=True)
    @patch.object(
        TapirOrderBuilder,
        "build_tapir_order_from_shopping_cart_serializer",
        autospec=True,
    )
    @patch.object(
        BestellWizardOrderValidator, "is_cancellation_policy_required", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "is_contract_required", autospec=True)
    @patch.object(
        PersonalDataValidator, "validate_personal_data_new_member", autospec=True
    )
    def test_validateOrderAndUserData_cancellationPolicyNotRequiredAndNotAccepted_noErrorRaised(
        self,
        mock_validate_personal_data_new_member: Mock,
        mock_is_contract_required: Mock,
        mock_is_cancellation_policy_required: Mock,
        mock_build_tapir_order_from_shopping_cart_serializer: Mock,
        mock_validate_order: Mock,
        mock_legal_status_is_cooperative: Mock,
        mock_legal_status_is_association: Mock,
        mock_validate_distribution_channels: Mock,
    ):
        pickup_location_ids = Mock()
        contract_start_date = Mock()
        shopping_cart = Mock()
        order = {}
        distribution_channels = Mock()
        data = {
            "personal_data": {
                "email": "test_mail",
                "phone_number": "test_phone_number",
                "iban": "test_iban",
                "account_owner": "test_account_owner",
            },
            "payment_rhythm": "test_payment_rhythm",
            "sepa_allowed": True,
            "shopping_cart_waiting_list": {},
            "growing_period_id": "test_period",
            "shopping_cart_order": shopping_cart,
            "cancellation_policy_read": False,
            "solidarity_contribution": 12,
            "pickup_location_ids": pickup_location_ids,
            "distribution_channels": distribution_channels,
        }
        cache = Mock()
        mock_is_contract_required.return_value = False
        mock_is_cancellation_policy_required.return_value = False
        mock_build_tapir_order_from_shopping_cart_serializer.return_value = order
        mock_legal_status_is_cooperative.return_value = False
        mock_legal_status_is_association.return_value = False

        BestellWizardOrderValidator.validate_order_and_user_data_and_distribution_channels(
            validated_serializer_data=data,
            contract_start_date=contract_start_date,
            cache=cache,
        )

        mock_validate_personal_data_new_member.assert_called_once_with(
            email="test_mail",
            phone_number="test_phone_number",
            iban="test_iban",
            account_owner="test_account_owner",
            cache=cache,
            check_waiting_list=True,
            payment_rhythm="test_payment_rhythm",
        )
        mock_is_contract_required.assert_called_once_with(order=order, cache=cache)
        mock_build_tapir_order_from_shopping_cart_serializer.assert_called_once_with(
            shopping_cart=shopping_cart, cache=cache
        )
        mock_is_cancellation_policy_required.assert_called_once_with(
            order=order, solidarity_contribution=12
        )
        mock_validate_order.assert_called_once_with(
            growing_period_id="test_period",
            pickup_location_ids=pickup_location_ids,
            contract_start_date=contract_start_date,
            waiting_list_shopping_cart={},
            order=order,
            cache=cache,
        )
        mock_legal_status_is_cooperative.assert_called_once_with(cache=cache)
        mock_validate_distribution_channels.assert_called_once_with(
            distribution_channels, cache=cache
        )

    @patch.object(
        SolidarityValidator, "is_the_ordered_solidarity_allowed", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "validate_order", autospec=True)
    @patch.object(
        TapirOrderBuilder,
        "build_tapir_order_from_shopping_cart_serializer",
        autospec=True,
    )
    @patch.object(
        BestellWizardOrderValidator, "is_cancellation_policy_required", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "is_contract_required", autospec=True)
    @patch.object(
        PersonalDataValidator, "validate_personal_data_new_member", autospec=True
    )
    def test_validateOrderAndUserData_solidarityNotAllowed_raisesValidationError(
        self,
        mock_validate_personal_data_new_member: Mock,
        mock_is_contract_required: Mock,
        mock_is_cancellation_policy_required: Mock,
        mock_build_tapir_order_from_shopping_cart_serializer: Mock,
        mock_validate_order: Mock,
        mock_is_the_ordered_solidarity_allowed: Mock,
    ):
        pickup_location_ids = Mock()
        contract_start_date = Mock()
        shopping_cart = Mock()
        order = Mock()
        data = {
            "personal_data": {
                "email": "test_mail",
                "phone_number": "test_phone_number",
                "iban": "test_iban",
                "account_owner": "test_account_owner",
            },
            "payment_rhythm": "test_payment_rhythm",
            "sepa_allowed": True,
            "shopping_cart_waiting_list": {},
            "growing_period_id": "test_period",
            "shopping_cart_order": shopping_cart,
            "solidarity_contribution": 12,
            "pickup_location_ids": pickup_location_ids,
        }
        cache = Mock()
        mock_is_contract_required.return_value = False
        mock_is_cancellation_policy_required.return_value = False
        mock_build_tapir_order_from_shopping_cart_serializer.return_value = order
        mock_is_the_ordered_solidarity_allowed.return_value = False

        with self.assertRaisesMessage(ValidationError, "Solidarbeitrag zu niedrig"):
            BestellWizardOrderValidator.validate_order_and_user_data_and_distribution_channels(
                validated_serializer_data=data,
                contract_start_date=contract_start_date,
                cache=cache,
            )

        mock_validate_personal_data_new_member.assert_called_once_with(
            email="test_mail",
            phone_number="test_phone_number",
            iban="test_iban",
            account_owner="test_account_owner",
            cache=cache,
            check_waiting_list=True,
            payment_rhythm="test_payment_rhythm",
        )
        mock_is_contract_required.assert_called_once_with(order=order, cache=cache)
        mock_build_tapir_order_from_shopping_cart_serializer.assert_called_once_with(
            shopping_cart=shopping_cart, cache=cache
        )
        mock_is_cancellation_policy_required.assert_called_once_with(
            order=order, solidarity_contribution=12
        )
        mock_validate_order.assert_called_once_with(
            growing_period_id="test_period",
            pickup_location_ids=pickup_location_ids,
            contract_start_date=contract_start_date,
            waiting_list_shopping_cart={},
            order=order,
            cache=cache,
        )
        mock_is_the_ordered_solidarity_allowed.assert_called_once_with(
            amount=12, start_date=contract_start_date, order=order, cache=cache
        )

    @patch.object(
        BestellWizardOrderValidator, "validate_distribution_channels", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "validate_coop_content", autospec=True)
    @patch(
        "tapir.bestell_wizard.services.bestell_wizard_order_validator.legal_status_is_cooperative",
        autospec=True,
    )
    @patch.object(
        SolidarityValidator, "is_the_ordered_solidarity_allowed", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "validate_order", autospec=True)
    @patch.object(
        TapirOrderBuilder,
        "build_tapir_order_from_shopping_cart_serializer",
        autospec=True,
    )
    @patch.object(
        BestellWizardOrderValidator, "is_cancellation_policy_required", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "is_contract_required", autospec=True)
    @patch.object(
        PersonalDataValidator, "validate_personal_data_new_member", autospec=True
    )
    def test_validateOrderAndUserData_statusIsCooperative_validatesCoopContent(
        self,
        mock_validate_personal_data_new_member: Mock,
        mock_is_contract_required: Mock,
        mock_is_cancellation_policy_required: Mock,
        mock_build_tapir_order_from_shopping_cart_serializer: Mock,
        mock_validate_order: Mock,
        mock_is_the_ordered_solidarity_allowed: Mock,
        mock_legal_status_is_cooperative: Mock,
        mock_validate_coop_content: Mock,
        mock_validate_distribution_channels: Mock,
    ):
        pickup_location_ids = Mock()
        contract_start_date = Mock()
        shopping_cart = Mock()
        order = Mock()
        distribution_channels = Mock()
        data = {
            "personal_data": {
                "email": "test_mail",
                "phone_number": "test_phone_number",
                "iban": "test_iban",
                "account_owner": "test_account_owner",
            },
            "payment_rhythm": "test_payment_rhythm",
            "sepa_allowed": True,
            "shopping_cart_waiting_list": {},
            "growing_period_id": "test_period",
            "shopping_cart_order": shopping_cart,
            "solidarity_contribution": 12,
            "pickup_location_ids": pickup_location_ids,
            "distribution_channels": distribution_channels,
        }
        cache = Mock()
        mock_is_contract_required.return_value = False
        mock_is_cancellation_policy_required.return_value = False
        mock_build_tapir_order_from_shopping_cart_serializer.return_value = order
        mock_is_the_ordered_solidarity_allowed.return_value = True
        mock_legal_status_is_cooperative.return_value = True

        BestellWizardOrderValidator.validate_order_and_user_data_and_distribution_channels(
            validated_serializer_data=data,
            contract_start_date=contract_start_date,
            cache=cache,
        )

        mock_validate_personal_data_new_member.assert_called_once_with(
            email="test_mail",
            phone_number="test_phone_number",
            iban="test_iban",
            account_owner="test_account_owner",
            cache=cache,
            check_waiting_list=True,
            payment_rhythm="test_payment_rhythm",
        )
        mock_is_contract_required.assert_called_once_with(order=order, cache=cache)
        mock_build_tapir_order_from_shopping_cart_serializer.assert_called_once_with(
            shopping_cart=shopping_cart, cache=cache
        )
        mock_is_cancellation_policy_required.assert_called_once_with(
            order=order, solidarity_contribution=12
        )
        mock_validate_order.assert_called_once_with(
            growing_period_id="test_period",
            pickup_location_ids=pickup_location_ids,
            contract_start_date=contract_start_date,
            waiting_list_shopping_cart={},
            order=order,
            cache=cache,
        )
        mock_is_the_ordered_solidarity_allowed.assert_called_once_with(
            amount=12, start_date=contract_start_date, order=order, cache=cache
        )
        mock_legal_status_is_cooperative.assert_called_once_with(cache=cache)
        mock_validate_coop_content.assert_called_once_with(
            validated_data=data, order=order, cache=cache
        )
        mock_validate_distribution_channels.assert_called_once_with(
            distribution_channels, cache=cache
        )

    @patch.object(
        BestellWizardOrderValidator, "validate_distribution_channels", autospec=True
    )
    @patch.object(
        BestellWizardOrderValidator, "validate_association_content", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "validate_coop_content", autospec=True)
    @patch(
        "tapir.bestell_wizard.services.bestell_wizard_order_validator.legal_status_is_association",
        autospec=True,
    )
    @patch(
        "tapir.bestell_wizard.services.bestell_wizard_order_validator.legal_status_is_cooperative",
        autospec=True,
    )
    @patch.object(
        SolidarityValidator, "is_the_ordered_solidarity_allowed", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "validate_order", autospec=True)
    @patch.object(
        TapirOrderBuilder,
        "build_tapir_order_from_shopping_cart_serializer",
        autospec=True,
    )
    @patch.object(
        BestellWizardOrderValidator, "is_cancellation_policy_required", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "is_contract_required", autospec=True)
    @patch.object(
        PersonalDataValidator, "validate_personal_data_new_member", autospec=True
    )
    def test_validateOrderAndUserData_statusIsNeitherCooperativeNorAssociation_doesntValidateCoopAndAssociationContent(
        self,
        mock_validate_personal_data_new_member: Mock,
        mock_is_contract_required: Mock,
        mock_is_cancellation_policy_required: Mock,
        mock_build_tapir_order_from_shopping_cart_serializer: Mock,
        mock_validate_order: Mock,
        mock_is_the_ordered_solidarity_allowed: Mock,
        mock_legal_status_is_cooperative: Mock,
        mock_legal_status_is_association: Mock,
        mock_validate_coop_content: Mock,
        mock_validate_association_content: Mock,
        mock_validate_distribution_channels: Mock,
    ):
        pickup_location_ids = Mock()
        contract_start_date = Mock()
        shopping_cart = Mock()
        order = Mock()
        distribution_channels = Mock()
        data = {
            "personal_data": {
                "email": "test_mail",
                "phone_number": "test_phone_number",
                "iban": "test_iban",
                "account_owner": "test_account_owner",
            },
            "payment_rhythm": "test_payment_rhythm",
            "sepa_allowed": True,
            "shopping_cart_waiting_list": {},
            "growing_period_id": "test_period",
            "shopping_cart_order": shopping_cart,
            "solidarity_contribution": 12,
            "pickup_location_ids": pickup_location_ids,
            "distribution_channels": distribution_channels,
        }
        cache = Mock()
        mock_is_contract_required.return_value = False
        mock_is_cancellation_policy_required.return_value = False
        mock_build_tapir_order_from_shopping_cart_serializer.return_value = order
        mock_is_the_ordered_solidarity_allowed.return_value = True
        mock_legal_status_is_cooperative.return_value = False
        mock_legal_status_is_association.return_value = False

        BestellWizardOrderValidator.validate_order_and_user_data_and_distribution_channels(
            validated_serializer_data=data,
            contract_start_date=contract_start_date,
            cache=cache,
        )

        mock_validate_personal_data_new_member.assert_called_once_with(
            email="test_mail",
            phone_number="test_phone_number",
            iban="test_iban",
            account_owner="test_account_owner",
            cache=cache,
            check_waiting_list=True,
            payment_rhythm="test_payment_rhythm",
        )
        mock_is_contract_required.assert_called_once_with(order=order, cache=cache)
        mock_build_tapir_order_from_shopping_cart_serializer.assert_called_once_with(
            shopping_cart=shopping_cart, cache=cache
        )
        mock_is_cancellation_policy_required.assert_called_once_with(
            order=order, solidarity_contribution=12
        )
        mock_validate_order.assert_called_once_with(
            growing_period_id="test_period",
            pickup_location_ids=pickup_location_ids,
            contract_start_date=contract_start_date,
            waiting_list_shopping_cart={},
            order=order,
            cache=cache,
        )
        mock_is_the_ordered_solidarity_allowed.assert_called_once_with(
            amount=12, start_date=contract_start_date, order=order, cache=cache
        )
        mock_legal_status_is_cooperative.assert_called_once_with(cache=cache)
        mock_validate_coop_content.assert_not_called()
        mock_validate_association_content.assert_not_called()
        mock_validate_distribution_channels.assert_called_once_with(
            distribution_channels, cache=cache
        )

    @patch.object(
        BestellWizardOrderValidator, "validate_distribution_channels", autospec=True
    )
    @patch.object(
        BestellWizardOrderValidator, "validate_association_content", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "validate_coop_content", autospec=True)
    @patch(
        "tapir.bestell_wizard.services.bestell_wizard_order_validator.legal_status_is_association",
        autospec=True,
    )
    @patch(
        "tapir.bestell_wizard.services.bestell_wizard_order_validator.legal_status_is_cooperative",
        autospec=True,
    )
    @patch.object(
        SolidarityValidator, "is_the_ordered_solidarity_allowed", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "validate_order", autospec=True)
    @patch.object(
        TapirOrderBuilder,
        "build_tapir_order_from_shopping_cart_serializer",
        autospec=True,
    )
    @patch.object(
        BestellWizardOrderValidator, "is_cancellation_policy_required", autospec=True
    )
    @patch.object(BestellWizardOrderValidator, "is_contract_required", autospec=True)
    @patch.object(
        PersonalDataValidator, "validate_personal_data_new_member", autospec=True
    )
    @patch.object(
        AssociationDepositPolicy, "validate_registration_selection", autospec=True
    )
    def test_validateOrderAndUserData_statusIsAssociation_validatesAssociationContent(
        self,
        mock_validate_registration_selection: MagicMock,
        mock_validate_personal_data_new_member: Mock,
        mock_is_contract_required: Mock,
        mock_is_cancellation_policy_required: Mock,
        mock_build_tapir_order_from_shopping_cart_serializer: Mock,
        mock_validate_order: Mock,
        mock_is_the_ordered_solidarity_allowed: Mock,
        mock_legal_status_is_cooperative: Mock,
        mock_legal_status_is_association: Mock,
        mock_validate_coop_content: Mock,
        mock_validate_association_content: Mock,
        mock_validate_distribution_channels: Mock,
    ):
        pickup_location_ids = Mock()
        contract_start_date = Mock()
        shopping_cart = {"product": 0}
        order = Mock()
        distribution_channels = Mock()
        data = {
            "personal_data": {
                "email": "test_mail",
                "phone_number": "test_phone_number",
                "iban": "test_iban",
                "account_owner": "test_account_owner",
            },
            "payment_rhythm": "test_payment_rhythm",
            "sepa_allowed": True,
            "shopping_cart_order": shopping_cart,
            "shopping_cart_waiting_list": {"waiting_product": 1},
            "growing_period_id": "test_period",
            "association_deposit_amount": 200,
            "association_deposit_payment_option": "once",
            "solidarity_contribution": 12,
            "pickup_location_ids": pickup_location_ids,
            "distribution_channels": distribution_channels,
            "association_membership_type_id": "test_membership_type_id",
        }
        cache = Mock()
        mock_is_contract_required.return_value = False
        mock_is_cancellation_policy_required.return_value = False
        mock_build_tapir_order_from_shopping_cart_serializer.return_value = order
        mock_is_the_ordered_solidarity_allowed.return_value = True
        mock_legal_status_is_cooperative.return_value = False
        mock_legal_status_is_association.return_value = True

        BestellWizardOrderValidator.validate_order_and_user_data_and_distribution_channels(
            validated_serializer_data=data,
            contract_start_date=contract_start_date,
            cache=cache,
        )

        mock_validate_personal_data_new_member.assert_called_once_with(
            email="test_mail",
            phone_number="test_phone_number",
            iban="test_iban",
            account_owner="test_account_owner",
            cache=cache,
            check_waiting_list=True,
            payment_rhythm="test_payment_rhythm",
        )
        mock_is_contract_required.assert_called_once_with(order=order, cache=cache)
        mock_build_tapir_order_from_shopping_cart_serializer.assert_called_once_with(
            shopping_cart=shopping_cart, cache=cache
        )
        mock_is_cancellation_policy_required.assert_called_once_with(
            order=order, solidarity_contribution=12
        )
        mock_validate_order.assert_called_once_with(
            growing_period_id="test_period",
            pickup_location_ids=pickup_location_ids,
            contract_start_date=contract_start_date,
            waiting_list_shopping_cart={"waiting_product": 1},
            order=order,
            cache=cache,
        )
        mock_is_the_ordered_solidarity_allowed.assert_called_once_with(
            amount=12, start_date=contract_start_date, order=order, cache=cache
        )
        mock_legal_status_is_cooperative.assert_called_once_with(cache=cache)
        mock_validate_coop_content.assert_not_called()
        mock_validate_association_content.assert_called_once_with(
            association_membership_type_id="test_membership_type_id",
            order=order,
            cache=cache,
        )
        mock_validate_distribution_channels.assert_called_once_with(
            distribution_channels, cache=cache
        )

        mock_validate_registration_selection.assert_called_once_with(
            amount=200, has_products=True, cache=cache, payment_option="once"
        )
