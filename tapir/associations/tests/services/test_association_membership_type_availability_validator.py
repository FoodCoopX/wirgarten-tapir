from tapir.associations.services.association_membership_type_availability_validator import (
    AssociationMembershipTypeAvailabilityValidator,
)
from tapir.associations.tests.factories import AssociationMembershipTypeFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestAssociationMembershipTypeAvailabilityValidator(TapirIntegrationTest):
    def test_isSelectableType_default_returnsTrue(self):
        self.assertTrue(
            AssociationMembershipTypeAvailabilityValidator.is_selectable_type(
                is_supporting=False, is_hidden=False, is_deleted=False
            )
        )

    def test_isSelectableType_supporting_returnsFalse(self):
        self.assertFalse(
            AssociationMembershipTypeAvailabilityValidator.is_selectable_type(
                is_supporting=True, is_hidden=False, is_deleted=False
            )
        )

    def test_isSelectableType_hidden_returnsFalse(self):
        self.assertFalse(
            AssociationMembershipTypeAvailabilityValidator.is_selectable_type(
                is_supporting=False, is_hidden=True, is_deleted=False
            )
        )

    def test_isSelectableType_deleted_returnsFalse(self):
        self.assertFalse(
            AssociationMembershipTypeAvailabilityValidator.is_selectable_type(
                is_supporting=False, is_hidden=False, is_deleted=True
            )
        )

    def test_atLeastOneSelectableTypeRemains_candidateSelectable_returnsTrue(self):
        self.assertTrue(
            AssociationMembershipTypeAvailabilityValidator.at_least_one_selectable_type_remains(
                existing_id=None,
                is_supporting=False,
                is_hidden=False,
                is_deleted=False,
            )
        )

    def test_atLeastOneSelectableTypeRemains_candidateNotSelectableAndOtherExists_returnsTrue(
        self,
    ):
        AssociationMembershipTypeFactory.create()

        self.assertTrue(
            AssociationMembershipTypeAvailabilityValidator.at_least_one_selectable_type_remains(
                existing_id=None,
                is_supporting=True,
                is_hidden=False,
                is_deleted=False,
            )
        )

    def test_atLeastOneSelectableTypeRemains_candidateNotSelectableAndNoOther_returnsFalse(
        self,
    ):
        self.assertFalse(
            AssociationMembershipTypeAvailabilityValidator.at_least_one_selectable_type_remains(
                existing_id=None,
                is_supporting=True,
                is_hidden=False,
                is_deleted=False,
            )
        )

    def test_atLeastOneSelectableTypeRemains_onlyCandidateExcluded_returnsFalse(self):
        membership_type = AssociationMembershipTypeFactory.create()

        self.assertFalse(
            AssociationMembershipTypeAvailabilityValidator.at_least_one_selectable_type_remains(
                existing_id=membership_type.id,
                is_supporting=True,
                is_hidden=False,
                is_deleted=False,
            )
        )
