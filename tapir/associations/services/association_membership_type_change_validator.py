from django.core.exceptions import ValidationError

from tapir.associations.models import AssociationMembershipType
from tapir.associations.services.association_membership_type_availability_validator import (
    AssociationMembershipTypeAvailabilityValidator,
)
from tapir.wirgarten.utils import legal_status_is_association


class AssociationMembershipTypeChangeValidator:
    @classmethod
    def validate(
        cls,
        existing_membership_type: AssociationMembershipType | None,
        is_supporting: bool,
        is_hidden: bool,
        is_deleted: bool,
        cache: dict,
    ) -> None:
        cls._validate_only_one_supporting_membership(
            existing_membership_type=existing_membership_type,
            is_supporting=is_supporting,
            is_deleted=is_deleted,
        )
        cls._validate_at_least_one_selectable_type_remains(
            existing_membership_type=existing_membership_type,
            is_supporting=is_supporting,
            is_hidden=is_hidden,
            is_deleted=is_deleted,
            cache=cache,
        )

    @classmethod
    def _validate_only_one_supporting_membership(
        cls,
        existing_membership_type: AssociationMembershipType | None,
        is_supporting: bool,
        is_deleted: bool,
    ) -> None:
        if not is_supporting or is_deleted:
            return

        existing_supporting_types = AssociationMembershipType.objects.filter(
            is_supporting_membership=True, deleted=False
        )
        if existing_membership_type is not None:
            existing_supporting_types = existing_supporting_types.exclude(
                pk=existing_membership_type.pk
            )
        if existing_supporting_types.exists():
            raise ValidationError(
                {
                    "is_supporting_membership": (
                        "Es kann nur ein Mitgliedschaftstyp als "
                        "Fördermitgliedschaft markiert werden."
                    )
                }
            )

    @classmethod
    def _validate_at_least_one_selectable_type_remains(
        cls,
        existing_membership_type: AssociationMembershipType | None,
        is_supporting: bool,
        is_hidden: bool,
        is_deleted: bool,
        cache: dict,
    ) -> None:
        if not legal_status_is_association(cache=cache):
            return

        if AssociationMembershipTypeAvailabilityValidator.at_least_one_selectable_type_remains(
            existing_id=(
                existing_membership_type.pk
                if existing_membership_type is not None
                else None
            ),
            is_supporting=is_supporting,
            is_hidden=is_hidden,
            is_deleted=is_deleted,
        ):
            return

        raise ValidationError(
            {
                "non_field_errors": [
                    AssociationMembershipTypeAvailabilityValidator.ERROR_MESSAGE
                ]
            }
        )
