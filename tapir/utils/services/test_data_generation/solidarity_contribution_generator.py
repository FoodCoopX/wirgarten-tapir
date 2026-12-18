import random
from datetime import date

from django.db.models import F

from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.services.test_data_generation.user_generator import UserGenerator
from tapir.wirgarten.models import Member
from tapir.wirgarten.service.member import annotate_member_queryset_with_monthly_payment
from tapir.wirgarten.utils import get_today


class SolidarityContributionGenerator:
    POSSIBLE_AMOUNTS = [-20, -15, -10, -5, 5, 10, 15, 20]

    # Every second member gets a contribution: that is enough to see the feature on a sampled demo
    # member and to produce solidarity payments and invoices. The seed keeps the distribution
    # reproducible, so a demo instance and a test always see the same members.
    COVERAGE = 0.5
    RANDOM_SEED = "wirgarten-solidarity"

    @classmethod
    def generate_solidarity_contributions(cls):
        random.seed(cls.RANDOM_SEED)
        cache = {}

        reference_date = get_today(cache=cache)
        members = list(
            annotate_member_queryset_with_monthly_payment(
                queryset=Member.objects.all(), reference_date=reference_date
            )
        )
        if len(members) == 0:
            print("No members found, skipping solidarity contribution generation")
            return

        members_with_contribution = random.sample(
            members, k=max(1, round(len(members) * cls.COVERAGE))
        )
        contributions_to_create = [
            cls._generate_solidarity_contribution_for_member(
                member=member, reference_date=reference_date, cache=cache
            )
            for member in members_with_contribution
        ]

        SolidarityContribution.objects.bulk_create(contributions_to_create)
        SolidarityContribution.objects.update(created_at=F("start_date"))
        print(f"Created {len(contributions_to_create)} solidarity contributions...")

    @classmethod
    def _generate_solidarity_contribution_for_member(
        cls, member, reference_date: date, cache: dict
    ) -> SolidarityContribution:
        maximum_negative_amount = min(20, member.monthly_payment)
        possible_amounts_for_this_member = [
            amount
            for amount in cls.POSSIBLE_AMOUNTS
            if amount > 0 or -amount <= maximum_negative_amount
        ]
        possible_amounts_for_this_member.append(
            random.random() * (20 + maximum_negative_amount) - maximum_negative_amount
        )

        subscriptions = TapirCache.get_active_and_future_subscriptions_by_member_id(
            cache=cache, reference_date=reference_date
        ).get(member.id, [])
        if len(subscriptions) == 0:
            growing_period = TapirCache.get_growing_period_at_date(
                reference_date=reference_date, cache=cache
            )
            # A contribution starts with a contract: on a delivery week Monday.
            start_date = UserGenerator.get_contract_start_date(
                reference_date=growing_period.start_date, growing_period=growing_period
            )
            end_date = growing_period.end_date
        else:
            # Prefer a contract that is running today: the contribution then shows in the current
            # period and not only in a past or a future one.
            running_today = [
                subscription
                for subscription in subscriptions
                if subscription.start_date <= reference_date <= subscription.end_date
            ]
            subscription = random.choice(running_today or subscriptions)
            start_date = subscription.start_date
            end_date = subscription.end_date

        admin_confirmed = (
            subscription.admin_confirmed
            if subscriptions
            else UserGenerator.get_confirmation_datetime(start_date, cache=cache)
        )
        return SolidarityContribution(
            member=member,
            amount=random.choice(possible_amounts_for_this_member),
            admin_confirmed=admin_confirmed,
            start_date=start_date,
            end_date=end_date,
        )
