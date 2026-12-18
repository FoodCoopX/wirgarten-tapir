import datetime
from decimal import Decimal

from django.db.models import Sum
from tapir.mail.models import StaticSegmentRecipient

from tapir.associations.models import AssociationMembership
from tapir.configuration.parameter import get_parameter_value
from tapir.payments.config import ONE_OFF_TRANSACTION_TYPES
from tapir.payments.services.mandate_reference_provider import MandateReferenceProvider
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.payments.services.month_payment_builder import MonthPaymentBuilder
from tapir.payments.services.month_payment_builder_association_membership import (
    MonthPaymentBuilderAssociationMembership,
)
from tapir.payments.services.month_payment_builder_delivery_charges import (
    MonthPaymentBuilderDeliveryCharges,
)
from tapir.payments.services.month_payment_builder_solidarity_contributions import (
    MonthPaymentBuilderSolidarityContributions,
)
from tapir.payments.services.month_payment_builder_subscriptions import (
    MonthPaymentBuilderSubscriptions,
)
from tapir.payments.types import TapirContract
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.pickup_locations.services.pickup_location_delivery_charge_service import (
    PickupLocationDeliveryChargeService,
)
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_first_of_next_month
from tapir.wirgarten.constants import CUSTOM_CYCLE
from tapir.wirgarten.models import Member, Payment, Subscription
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import format_currency, format_date, get_today


class MemberPaymentMailTokenService:
    NO_DEBIT_TEXT = "Kein Einzug geplant"
    MAX_MONTHS_TO_PROJECT = 12

    @classmethod
    def get_next_debit_date(
        cls, recipient: Member | StaticSegmentRecipient, cache: dict
    ) -> str:
        if not isinstance(recipient, Member):
            return cls.NO_DEBIT_TEXT

        earliest_stored_due_date = cls._get_earliest_stored_due_date(
            member=recipient, cache=cache
        )
        earliest_generated_due_date = cls._get_earliest_generated_due_date(
            member=recipient,
            project_until=earliest_stored_due_date,
            cache=cache,
        )
        due_dates = [
            due_date
            for due_date in [earliest_stored_due_date, earliest_generated_due_date]
            if due_date is not None
        ]
        if not due_dates:
            return cls.NO_DEBIT_TEXT
        return format_date(min(due_dates))

    @classmethod
    def get_regular_recurring_amount(
        cls, recipient: Member | StaticSegmentRecipient, cache: dict
    ) -> str:
        if not isinstance(recipient, Member):
            return format_currency(0)

        regular_period = cls._get_regular_period(member=recipient, cache=cache)
        if regular_period is None:
            return format_currency(0)

        range_start, range_end = regular_period
        return format_currency(
            cls._get_recurring_total(
                member=recipient,
                range_start=range_start,
                range_end=range_end,
                cache=cache,
            )
        )

    @classmethod
    def get_one_time_amount(
        cls, recipient: Member | StaticSegmentRecipient, cache: dict
    ) -> str:
        if not isinstance(recipient, Member):
            return format_currency(0)

        total = (
            cls._get_upcoming_due_payments(member=recipient, cache=cache)
            .filter(type__in=ONE_OFF_TRANSACTION_TYPES)
            .aggregate(total=Sum("amount"))["total"]
        )
        return format_currency(total or 0)

    @classmethod
    def get_mandate_reference(
        cls, recipient: Member | StaticSegmentRecipient, cache: dict
    ) -> str:
        if not isinstance(recipient, Member):
            return ""

        mandate_reference = MandateReferenceProvider.get_mandate_ref(
            member=recipient, cache=cache
        )
        if mandate_reference is None:
            return ""
        return mandate_reference.ref

    @classmethod
    def _get_upcoming_due_payments(cls, member: Member, cache: dict):
        return Payment.objects.filter(
            mandate_ref__member_id=member.id,
            status=Payment.PaymentStatus.OPEN,
            due_date__gte=get_today(cache=cache),
        )

    @classmethod
    def _get_earliest_stored_due_date(
        cls, member: Member, cache: dict
    ) -> datetime.date | None:
        return (
            cls._get_upcoming_due_payments(member=member, cache=cache)
            .order_by("due_date")
            .values_list("due_date", flat=True)
            .first()
        )

    @classmethod
    def _get_earliest_generated_due_date(
        cls, member: Member, project_until: datetime.date | None, cache: dict
    ) -> datetime.date | None:
        today = get_today(cache=cache)
        current_month = today.replace(day=1)
        generated_payments = set()
        for _ in range(cls.MAX_MONTHS_TO_PROJECT):
            if project_until is not None and current_month > project_until:
                return None

            payments = MonthPaymentBuilder.build_payments_for_month(
                reference_date=current_month,
                cache=cache,
                generated_payments=generated_payments,
                member_id=member.id,
            )
            due_dates = [
                payment.due_date for payment in payments if payment.due_date >= today
            ]
            if due_dates:
                return min(due_dates)

            generated_payments.update(payments)
            current_month = get_first_of_next_month(current_month)

        return None

    @classmethod
    def _get_regular_period(
        cls, member: Member, cache: dict
    ) -> tuple[datetime.date, datetime.date] | None:
        reference_date = cls._get_date_after_all_starts_and_trials(
            member=member, cache=cache
        )
        if reference_date is None:
            return None

        rhythm = MemberPaymentRhythmService.get_member_payment_rhythm(
            member=member, reference_date=reference_date, cache=cache
        )
        range_start = MemberPaymentRhythmService.get_first_day_of_rhythm_period(
            rhythm=rhythm, reference_date=reference_date, cache=cache
        )
        if range_start < reference_date:
            range_start = MemberPaymentRhythmService.get_last_day_of_rhythm_period(
                rhythm=rhythm, reference_date=reference_date, cache=cache
            ) + datetime.timedelta(days=1)
        range_end = MemberPaymentRhythmService.get_last_day_of_rhythm_period(
            rhythm=rhythm, reference_date=range_start, cache=cache
        )
        return range_start, range_end

    @classmethod
    def _get_date_after_all_starts_and_trials(
        cls, member: Member, cache: dict
    ) -> datetime.date | None:
        today = get_today(cache=cache)
        contracts = [
            contract
            for contract in [
                *TapirCache.get_all_subscriptions_for_member(
                    member_id=member.id, cache=cache
                ),
                *TapirCache.get_all_solidarity_contributions_for_member(
                    member_id=member.id, cache=cache
                ),
                *TapirCache.get_member_association_memberships(
                    cache=cache, member=member
                ),
            ]
            if contract.end_date is None or contract.end_date >= today
        ]
        if not contracts:
            return None

        return max(
            cls._get_first_regular_day(contract=contract, cache=cache)
            for contract in contracts
        )

    @classmethod
    def _get_first_regular_day(
        cls, contract: TapirContract, cache: dict
    ) -> datetime.date:
        if isinstance(contract, AssociationMembership):
            return contract.start_date

        last_day_of_trial = TrialPeriodManager.get_last_day_of_trial_period(
            contract=contract, cache=cache
        )
        if last_day_of_trial is None:
            return contract.start_date
        return max(contract.start_date, last_day_of_trial + datetime.timedelta(days=1))

    @classmethod
    def _get_recurring_total(
        cls,
        member: Member,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> Decimal:
        subscriptions = [
            subscription
            for subscription in MonthPaymentBuilderSubscriptions.get_current_and_renewed_subscriptions_ignoring_trial_state(
                cache=cache, first_of_month=range_start, member_id=member.id
            )
            if subscription.product.type.delivery_cycle != CUSTOM_CYCLE[0]
        ]
        solidarity_contributions = [
            contribution
            for contribution in MonthPaymentBuilderSolidarityContributions.get_solidarity_contributions_for_this_and_the_next_growing_period(
                cache=cache, first_of_month=range_start, is_in_trial=False
            )
            if contribution.member_id == member.id
        ]
        association_memberships = TapirCache.get_member_association_memberships(
            cache=cache, member=member
        )

        total = (
            MonthPaymentBuilderSubscriptions.get_total_to_pay(
                range_start=range_start,
                range_end=range_end,
                contracts=subscriptions,
                cache=cache,
            )
            + MonthPaymentBuilderSolidarityContributions.get_total_to_pay(
                range_start=range_start,
                range_end=range_end,
                contracts=solidarity_contributions,
                cache=cache,
            )
            + MonthPaymentBuilderAssociationMembership.get_total_to_pay(
                range_start=range_start,
                range_end=range_end,
                contracts=association_memberships,
                cache=cache,
            )
        )
        if get_parameter_value(
            key=ParameterKeys.DELIVERY_CHARGE_PER_PICKUP_LOCATION_ENABLED, cache=cache
        ):
            total += cls._get_delivery_charges_total(
                member=member,
                subscriptions=subscriptions,
                range_start=range_start,
                range_end=range_end,
                cache=cache,
            )
        return total

    @classmethod
    def _get_delivery_charges_total(
        cls,
        member: Member,
        subscriptions: list[Subscription],
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> Decimal:
        delivery_dates = (
            MonthPaymentBuilderDeliveryCharges.get_billable_delivery_dates_in_range(
                subscriptions=subscriptions,
                range_start=range_start,
                range_end=range_end,
                cache=cache,
            )
        )
        return sum(
            (
                PickupLocationDeliveryChargeService.get_delivery_charge_at_date(
                    pickup_location_id=MemberPickupLocationGetter.get_member_pickup_location_id_from_cache(
                        member_id=member.id, reference_date=delivery_date, cache=cache
                    ),
                    reference_date=delivery_date,
                    cache=cache,
                )
                for delivery_date in delivery_dates
            ),
            start=Decimal(0),
        )
