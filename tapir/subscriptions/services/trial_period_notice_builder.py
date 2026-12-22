import datetime

from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.coop_membership_cancellation_manager import (
    CoopMembershipCancellationManager,
)
from tapir.coop.services.membership_text_service import MembershipTextService
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.subscriptions.types import TrialPeriodNoticeEntry
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_today, legal_status_is_cooperative


class TrialPeriodNoticeBuilder:
    @classmethod
    def build_entries(cls, member: Member, cache: dict) -> list[TrialPeriodNoticeEntry]:
        if not get_parameter_value(ParameterKeys.TRIAL_PERIOD_ENABLED, cache=cache):
            return []

        # A renewed contract keeps the trial end date of the contract it follows,
        # the set merges both into a single entry.
        entries = {
            TrialPeriodNoticeEntry(
                label=f"{subscription.quantity} × {subscription.product.name}",
                trial_end_date=TrialPeriodManager.get_last_day_of_trial_period(
                    subscription, cache=cache
                ),
            )
            for subscription in TrialPeriodManager.get_subscriptions_in_trial_period(
                member.id, cache=cache
            )
            if subscription.cancellation_ts is None
        }

        if legal_status_is_cooperative(
            cache=cache
        ) and CoopMembershipCancellationManager.can_member_cancel_coop_membership(
            member=member, reference_date=get_today(cache=cache), cache=cache
        ):
            entries.add(
                TrialPeriodNoticeEntry(
                    label=MembershipTextService.get_membership_text(cache=cache),
                    trial_end_date=CoopMembershipCancellationManager.get_coop_entry_date(
                        member, cache=cache
                    )
                    - datetime.timedelta(days=1),
                )
            )

        return sorted(entries, key=lambda entry: (entry.trial_end_date, entry.label))
