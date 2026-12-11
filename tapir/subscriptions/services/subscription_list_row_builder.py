import datetime

from tapir.coop.services.member_number_service import MemberNumberService
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.subscriptions.services.subscription_price_calculator import (
    SubscriptionPriceCalculator,
)
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.subscriptions.types import SubscriptionListRow
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import Subscription
from tapir.wirgarten.utils import get_today


class SubscriptionListRowBuilder:
    @classmethod
    def build_row(cls, subscription: Subscription, cache: dict) -> SubscriptionListRow:
        # Expects the annotation of SubscriptionPriceCalculator.annotate_subscriptions_queryset_with_monthly_price
        today = get_today(cache=cache)
        member = subscription.member
        pickup_location = TapirCache.get_pickup_location_by_id(
            cache=cache,
            pickup_location_id=MemberPickupLocationGetter.get_member_pickup_location_id_from_cache(
                member_id=member.id, reference_date=today, cache=cache
            ),
        )

        return SubscriptionListRow(
            id=subscription.id,
            member_id=member.id,
            member_number=MemberNumberService.format_member_number_if_displayed(
                member=member, reference_date=today, cache=cache
            ),
            member_name=f"{member.first_name} {member.last_name}",
            member_email=member.email,
            created_at=subscription.created_at,
            start_date=subscription.start_date,
            end_date=subscription.end_date,
            cancelled_at=subscription.cancellation_ts,
            trial_end_date=cls._get_trial_end_date(
                subscription=subscription, cache=cache
            ),
            trial_disabled=subscription.trial_disabled,
            product_type_name=subscription.product.type.name,
            product_name=subscription.product.name,
            quantity=subscription.quantity,
            monthly_price=getattr(
                subscription, SubscriptionPriceCalculator.ANNOTATION_MONTHLY_PRICE
            ),
            price_overridden=subscription.price_override is not None,
            pickup_location_name=(
                None if pickup_location is None else pickup_location.name
            ),
        )

    @staticmethod
    def _get_trial_end_date(
        subscription: Subscription, cache: dict
    ) -> datetime.date | None:
        if not TrialPeriodManager.is_contract_in_trial(
            contract=subscription, cache=cache, reference_date=get_today(cache=cache)
        ):
            return None
        return TrialPeriodManager.get_last_day_of_trial_period(
            contract=subscription, cache=cache
        )
