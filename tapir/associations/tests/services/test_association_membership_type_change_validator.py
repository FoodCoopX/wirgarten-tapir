from django.core.exceptions import ValidationError

from tapir.associations.services.association_membership_type_availability_validator import (
    AssociationMembershipTypeAvailabilityValidator,
)
from tapir.associations.services.association_membership_type_change_validator import (
    AssociationMembershipTypeChangeValidator,
)
from tapir.associations.tests.factories import AssociationMembershipTypeFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION, LEGAL_STATUS_COOPERATIVE
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestAssociationMembershipTypeChangeValidator(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_validate_onlyTypeMarkedAsSupporting_returnsWithoutError(self):
        AssociationMembershipTypeChangeValidator.validate(
            existing_membership_type=None,
            is_supporting=True,
            is_hidden=False,
            is_deleted=False,
            cache={},
        )

    def test_validate_otherNonDeletedSupportingTypeExists_raisesError(self):
        AssociationMembershipTypeFactory.create(is_supporting_membership=True)

        with self.assertRaises(ValidationError) as context:
            AssociationMembershipTypeChangeValidator.validate(
                existing_membership_type=None,
                is_supporting=True,
                is_hidden=False,
                is_deleted=False,
                cache={},
            )

        self.assertIn("is_supporting_membership", context.exception.message_dict)

    def test_validate_currentSupportingTypeUpdated_returnsWithoutError(self):
        membership_type = AssociationMembershipTypeFactory.create(
            is_supporting_membership=True
        )

        AssociationMembershipTypeChangeValidator.validate(
            existing_membership_type=membership_type,
            is_supporting=True,
            is_hidden=False,
            is_deleted=False,
            cache={},
        )

    def test_validate_otherSupportingTypeDeleted_returnsWithoutError(self):
        AssociationMembershipTypeFactory.create(
            is_supporting_membership=True, deleted=True
        )

        AssociationMembershipTypeChangeValidator.validate(
            existing_membership_type=None,
            is_supporting=True,
            is_hidden=False,
            is_deleted=False,
            cache={},
        )

    def test_validate_associationAndNoSelectableTypeRemains_raisesError(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )

        with self.assertRaises(ValidationError) as context:
            AssociationMembershipTypeChangeValidator.validate(
                existing_membership_type=None,
                is_supporting=True,
                is_hidden=False,
                is_deleted=False,
                cache={},
            )

        self.assertEqual(
            [AssociationMembershipTypeAvailabilityValidator.ERROR_MESSAGE],
            context.exception.message_dict["non_field_errors"],
        )

    def test_validate_associationAndOtherSelectableTypeExists_returnsWithoutError(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        AssociationMembershipTypeFactory.create()

        AssociationMembershipTypeChangeValidator.validate(
            existing_membership_type=None,
            is_supporting=True,
            is_hidden=False,
            is_deleted=False,
            cache={},
        )

    def test_validate_notAssociationAndNoSelectableTypeRemains_returnsWithoutError(
        self,
    ):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_COOPERATIVE
        )

        AssociationMembershipTypeChangeValidator.validate(
            existing_membership_type=None,
            is_supporting=True,
            is_hidden=False,
            is_deleted=False,
            cache={},
        )
