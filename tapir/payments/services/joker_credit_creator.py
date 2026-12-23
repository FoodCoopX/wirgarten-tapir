import datetime

from tapir.configuration.parameter import get_parameter_value
from tapir.deliveries.models import Joker
from tapir.deliveries.services.joker_management_service import JokerManagementService
from tapir.deliveries.services.joker_value_service import JokerValueService
from tapir.deliveries.services.joker_wording_service import JokerWordingService
from tapir.payments.config import CREDIT_SOURCE_JOKER
from tapir.payments.models import MemberCredit
from tapir.payments.services.credit_payout_service import CreditPayoutService
from tapir.payments.services.intended_use_pattern_expander import (
    IntendedUsePatternExpander,
)
from tapir.utils.shortcuts import get_last_day_of_month
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import format_date


class JokerCreditCreator:
    @classmethod
    def create_credits_for_jokers(cls, reference_date: datetime.date, cache: dict):
        if not get_parameter_value(
            key=ParameterKeys.JOKERS_CREATE_MEMBER_CREDITS, cache=cache
        ):
            return

        member_credits = [
            cls._build_credit_for_joker(
                joker=joker, reference_date=reference_date, cache=cache
            )
            for joker in Joker.objects.filter(membercredit__isnull=True)
            if not JokerManagementService.can_joker_be_cancelled(
                joker=joker, reference_date=reference_date, cache=cache
            )
        ]
        MemberCredit.objects.bulk_create(member_credits)
        CreditPayoutService.create_payouts(credits=member_credits, cache=cache)

    @classmethod
    def _build_credit_for_joker(
        cls,
        joker: Joker,
        reference_date: datetime.date,
        cache: dict,
        due_date: datetime.date | None = None,
    ):
        delivery_date = JokerValueService.get_actual_delivery_date(
            member_id=joker.member.id, joker_date=joker.date, cache=cache
        )
        value_parts = JokerValueService.get_joker_credit_value_parts(
            member=joker.member, joker_date=joker.date, cache=cache
        )
        purpose = IntendedUsePatternExpander.expand_pattern_joker(
            pattern=get_parameter_value(
                key=ParameterKeys.PAYMENT_INTENDED_USE_JOKER_CREDIT, cache=cache
            ),
            member=joker.member,
            reference_date=reference_date,
            cache=cache,
        ).text

        joker_wording = JokerWordingService.get_wording(cache=cache)
        return MemberCredit(
            member=joker.member,
            joker=joker,
            amount=JokerValueService.get_total_value(value_parts),
            due_date=due_date or get_last_day_of_month(reference_date),
            purpose=purpose,
            comment=f"{joker_wording.singular} {joker_wording.participle} für die Abholung/Lieferung am {format_date(delivery_date)}\n"
            f"{JokerValueService.build_explanation(value_parts)}",
            source=CREDIT_SOURCE_JOKER,
        )
