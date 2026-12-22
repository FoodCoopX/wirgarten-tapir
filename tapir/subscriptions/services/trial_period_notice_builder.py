from tapir.configuration.parameter import get_parameter_value
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.subscriptions.types import TrialPeriodNoticeEntry
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys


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

        return sorted(entries, key=lambda entry: (entry.trial_end_date, entry.label))
