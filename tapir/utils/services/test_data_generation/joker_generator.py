import datetime
import random

from tapir.configuration.parameter import get_parameter_value
from tapir.deliveries.models import Joker
from tapir.deliveries.services.joker_management_service import JokerManagementService
from tapir.wirgarten.models import GrowingPeriod, Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_today


class JokerGenerator:
    @classmethod
    def generate_jokers(cls):
        if not get_parameter_value(ParameterKeys.JOKERS_ENABLED):
            return

        cache = {}
        payment_start_date = get_parameter_value(
            key=ParameterKeys.PAYMENT_START_DATE, cache=cache
        )
        for growing_period in GrowingPeriod.objects.filter(
            start_date__lte=get_today(cache=cache)
        ):
            for member in Member.objects.all().prefetch_related("subscription_set"):
                cls._generate_jokers_for_member(
                    member=member,
                    growing_period=growing_period,
                    payment_start_date=payment_start_date,
                    cache=cache,
                )

    @classmethod
    def _generate_jokers_for_member(
        cls,
        member: Member,
        growing_period: GrowingPeriod,
        payment_start_date: datetime.date,
        cache: dict,
    ):
        subscriptions = [
            subscription
            for subscription in member.subscription_set.all()
            if subscription.period_id == growing_period.id
        ]
        if not subscriptions:
            return
        subscriptions.sort(key=lambda subscription: subscription.start_date)
        start_date = subscriptions[0].start_date
        subscriptions.sort(key=lambda subscription: subscription.end_date)
        end_date = subscriptions[-1].end_date
        # A joker before the payment start has no invoice that its credit could reference,
        # so its payout would exist without a credit note. The demo only uses billable dates.
        start_date = max(start_date, payment_start_date)
        if start_date > end_date:
            return
        nb_jokers = random.randint(0, growing_period.max_jokers_per_member)
        for _ in range(nb_jokers):
            random_date = start_date + datetime.timedelta(
                days=random.randint(0, (end_date - start_date).days)
            )
            if JokerManagementService.does_member_have_a_joker_in_week(
                member_id=member.id, reference_date=random_date, cache=cache
            ) or not JokerManagementService.can_joker_be_used_relative_to_restrictions(
                member, random_date, cache=cache
            ):
                continue
            Joker.objects.create(member=member, date=random_date)
