from rest_framework.exceptions import (
    ValidationError as RestValidationError,
)

from tapir.associations.models import AssociationMembershipType
from tapir.associations.services.association_membership_type_availability_validator import (
    AssociationMembershipTypeAvailabilityValidator,
)
from tapir.wirgarten.utils import legal_status_is_association


class MembershipTypeCanBeRemovedValidator:
    @staticmethod
    def validate_membership_type_can_be_removed(
        membership_type: AssociationMembershipType, cache: dict
    ):
        if not legal_status_is_association(cache=cache):
            return

        if AssociationMembershipTypeAvailabilityValidator.at_least_one_selectable_type_remains(
            existing_id=membership_type.id,
            is_supporting=membership_type.is_supporting_membership,
            is_hidden=membership_type.hidden_in_bestell_wizard,
            is_deleted=True,
        ):
            return

        raise RestValidationError(
            AssociationMembershipTypeAvailabilityValidator.ERROR_MESSAGE
        )
