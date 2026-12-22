import dataclasses

from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.wirgarten.models import GrowingPeriod, Subscription


@dataclasses.dataclass
class GrowingPeriodContractCounts:
    subscriptions: int
    subscribed_members: int
    solidarity_contributions: int


class GrowingPeriodContractCounter:
    @classmethod
    def count_contracts(
        cls, growing_period: GrowingPeriod
    ) -> GrowingPeriodContractCounts:
        subscriptions = Subscription.objects.filter(period=growing_period)

        return GrowingPeriodContractCounts(
            subscriptions=subscriptions.count(),
            subscribed_members=subscriptions.values("member_id").distinct().count(),
            solidarity_contributions=SolidarityContribution.objects.filter(
                start_date__lte=growing_period.end_date,
                end_date__gte=growing_period.start_date,
            ).count(),
        )
