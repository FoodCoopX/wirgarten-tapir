import datetime

from django.core.exceptions import ValidationError

from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import Member


class MemberSupportingMembershipChecker:
    @classmethod
    def is_supporting_member(
        cls, member: Member, reference_date: datetime.date, cache: dict
    ) -> bool:
        membership = TapirCache.get_member_association_membership_at_date(
            cache=cache, member=member, reference_date=reference_date
        )
        return membership is not None and membership.type.is_supporting_membership

    @classmethod
    def validate_can_conclude_product_contract(
        cls, member: Member, contract_start_date: datetime.date, cache: dict
    ):
        if not cls.is_supporting_member(
            member=member, reference_date=contract_start_date, cache=cache
        ):
            return
        raise ValidationError(
            "Fördermitglieder können keine Produktverträge abschließen. Der "
            "Mitgliedschaftstyp der Vereinsmitgliedschaft muss zuerst geändert "
            "werden."
        )

    @classmethod
    def get_next_non_supporting_membership_start_date(
        cls, member: Member, reference_date: datetime.date, cache: dict
    ) -> datetime.date | None:
        candidates = [
            membership.start_date
            for membership in TapirCache.get_member_association_memberships(
                cache=cache, member=member
            )
            if membership.start_date > reference_date
            and not membership.type.is_supporting_membership
        ]
        return min(candidates) if candidates else None
