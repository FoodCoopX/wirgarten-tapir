from tapir.associations.models import AssociationMembershipType


class AssociationMembershipTypeAvailabilityValidator:
    ERROR_MESSAGE = (
        "Es muss mindestens ein sichtbarer Mitgliedschaftstyp existieren, "
        "der nicht als Fördermitgliedschaft markiert ist."
    )

    @classmethod
    def is_selectable_type(
        cls, is_supporting: bool, is_hidden: bool, is_deleted: bool
    ) -> bool:
        return not is_supporting and not is_hidden and not is_deleted

    @classmethod
    def at_least_one_selectable_type_remains(
        cls,
        existing_id: str | None,
        is_supporting: bool,
        is_hidden: bool,
        is_deleted: bool,
    ) -> bool:
        if cls.is_selectable_type(is_supporting, is_hidden, is_deleted):
            return True

        return (
            AssociationMembershipType.objects.filter(
                deleted=False,
                hidden_in_bestell_wizard=False,
                is_supporting_membership=False,
            )
            .exclude(pk=existing_id)
            .exists()
        )
