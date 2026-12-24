import datetime

from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.member_number_service import MemberNumberService
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import (
    legal_status_is_association,
    legal_status_is_cooperative,
)


class MemberNumberHelpTextBuilder:
    @classmethod
    def build_help_text(
        cls,
        member: Member,
        reference_date: datetime.date,
        is_admin: bool,
        cache: dict,
    ) -> str | None:
        """Explains when a hidden member number becomes visible, None if there is nothing to explain."""
        if not get_parameter_value(
            ParameterKeys.MEMBER_NUMBER_ONLY_AFTER_TRIAL, cache=cache
        ):
            return None

        if MemberNumberService.should_display_member_number(
            member=member, reference_date=reference_date, cache=cache
        ):
            return None

        if legal_status_is_association(cache=cache) and not get_parameter_value(
            ParameterKeys.ASSOCIATIONS_ENABLE_ASSOCIATION_MEMBERSHIPS, cache=cache
        ):
            # Without association memberships there is no start date to announce
            return None

        if is_admin:
            return cls.build_admin_text(cache=cache)
        return cls.build_member_text(cache=cache)

    @classmethod
    def build_member_text(cls, cache: dict) -> str:
        if legal_status_is_cooperative(cache=cache):
            condition = "du Mitglied der Genossenschaft bist"
        elif legal_status_is_association(cache=cache):
            condition = "deine Mitgliedschaft im Verein begonnen hat"
        else:
            condition = "deine Probezeit vorbei ist"
        return f"Deine Mitgliedsnummer siehst du hier, sobald {condition}."

    @classmethod
    def build_admin_text(cls, cache: dict) -> str:
        if legal_status_is_cooperative(cache=cache):
            condition = "das Mitglied der Genossenschaft beigetreten ist"
        elif legal_status_is_association(cache=cache):
            condition = "die Mitgliedschaft im Verein begonnen hat"
        else:
            condition = "die Probezeit des Mitglieds vorbei ist"
        text = f"Die Mitgliedsnummer erscheint hier, sobald {condition}."

        # The configuration only shows the parameter while the trial period is enabled
        if get_parameter_value(ParameterKeys.TRIAL_PERIOD_ENABLED, cache=cache):
            text += (
                " Das steuerst du in der Konfiguration mit "
                "„Mitgliedsnummer erst nach Ablauf der Probezeit vergeben“."
            )
        return text
