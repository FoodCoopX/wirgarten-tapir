from collections.abc import Collection

from django.db import transaction

from tapir.accounts.models import TapirUser
from tapir.bakery.models import (
    Bread,
    PreferredBread,
    PreferredBreadsChangedLogEntry,
)
from tapir.wirgarten.models import Member


class PreferredBreadService:
    @classmethod
    @transaction.atomic
    def set_preferred_breads(
        cls, member: Member, breads: Collection[Bread], actor: TapirUser | None
    ):
        """Replaces the member's favourites."""
        preferred, _ = PreferredBread.objects.get_or_create(member=member)
        old_breads = list(preferred.breads.all())
        if {bread.id for bread in old_breads} == {bread.id for bread in breads}:
            return

        preferred.breads.set(breads)
        PreferredBreadsChangedLogEntry().populate_breads(
            old_breads=old_breads, new_breads=breads, actor=actor, user=member
        ).save()
