from tapir.configuration.parameter import get_parameter_value
from tapir.deliveries.config import DELIVERY_DONATION_MODE_DISABLED
from tapir.deliveries.services.partial_month_calculation_mode_decider import (
    PartialMonthCalculationModeDecider,
)
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_today


class PaymentsHelpTextSettingsBuilder:
    @classmethod
    def build_settings(cls, member: Member, cache: dict) -> dict:
        today = get_today(cache=cache)
        return {
            "payment_due_day": get_parameter_value(
                key=ParameterKeys.PAYMENT_DUE_DAY, cache=cache
            ),
            "payment_rhythm": MemberPaymentRhythmService.get_member_payment_rhythm(
                member=member, reference_date=today, cache=cache
            ),
            "partial_month_proportional_mode_active": PartialMonthCalculationModeDecider.is_proportional_mode_active(
                first_of_month=today.replace(day=1), cache=cache
            ),
            "partial_month_proportional_start_date": get_parameter_value(
                key=ParameterKeys.PAYMENT_PARTIAL_MONTH_PROPORTIONAL_START_DATE,
                cache=cache,
            ),
            "joker_credits_enabled": get_parameter_value(
                key=ParameterKeys.JOKERS_ENABLED, cache=cache
            )
            and get_parameter_value(
                key=ParameterKeys.JOKERS_CREATE_MEMBER_CREDITS, cache=cache
            ),
            "delivery_donation_enabled": get_parameter_value(
                key=ParameterKeys.DELIVERY_DONATION_MODE, cache=cache
            )
            != DELIVERY_DONATION_MODE_DISABLED,
        }
