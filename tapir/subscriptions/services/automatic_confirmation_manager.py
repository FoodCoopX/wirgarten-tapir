import datetime

from django.db.models import Model, QuerySet

from tapir.configuration.parameter import get_parameter_value
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.subscriptions.services.pending_changes_decision_mail_sender import (
    PendingChangesDecisionMailSender,
)
from tapir.wirgarten.models import Subscription, CoopShareTransaction
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.get_next_delivery_date import get_next_delivery_date
from tapir.wirgarten.utils import get_today, get_now


class AutomaticConfirmationManager:
    @classmethod
    def auto_confirm_pending_changes_if_necessary(cls):
        cache = {}

        subscriptions = Subscription.objects.filter(
            admin_confirmed__isnull=True, auto_confirmed__isnull=True
        ).select_related("product__type")
        subscriptions_to_confirm = cls._get_objects_to_confirm(
            objects=subscriptions, field_name="start_date", cache=cache
        )
        Subscription.objects.filter(
            id__in=[subscription.id for subscription in subscriptions_to_confirm]
        ).update(auto_confirmed=get_now(cache=cache))

        transactions = CoopShareTransaction.objects.filter(
            admin_confirmed__isnull=True,
            auto_confirmed__isnull=True,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
        )
        transactions_to_confirm = cls._get_objects_to_confirm(
            objects=transactions, field_name="valid_at", cache=cache
        )
        CoopShareTransaction.objects.filter(
            id__in=[transaction.id for transaction in transactions_to_confirm]
        ).update(auto_confirmed=get_now(cache=cache))

        contributions = SolidarityContribution.objects.filter(
            admin_confirmed__isnull=True, auto_confirmed__isnull=True
        )
        contributions_to_confirm = cls._get_objects_to_confirm(
            objects=contributions, field_name="start_date", cache=cache
        )
        SolidarityContribution.objects.filter(
            id__in=[contribution.id for contribution in contributions_to_confirm]
        ).update(auto_confirmed=get_now(cache=cache))

        PendingChangesDecisionMailSender.send_confirmation_mails(
            subscriptions=subscriptions_to_confirm,
            share_transactions=transactions_to_confirm,
            solidarity_contributions=contributions_to_confirm,
        )

    @classmethod
    def _get_objects_to_confirm[T: Model](
        cls, objects: QuerySet[T], field_name: str, cache: dict
    ) -> list[T]:
        objects_to_confirm = []
        today = get_today(cache=cache)
        for obj in objects:
            object_valid_at = getattr(obj, field_name)
            if object_valid_at < today:
                objects_to_confirm.append(obj)
                continue

            first_delivery_after_validity = get_next_delivery_date(
                reference_date=object_valid_at, cache=cache
            )
            weekday_limit = get_parameter_value(
                ParameterKeys.MEMBER_PICKUP_LOCATION_CHANGE_UNTIL, cache=cache
            )
            date_after_which_the_object_must_be_confirmed = (
                first_delivery_after_validity
            )
            while (
                date_after_which_the_object_must_be_confirmed.weekday() != weekday_limit
            ):
                date_after_which_the_object_must_be_confirmed -= datetime.timedelta(
                    days=1
                )

            if date_after_which_the_object_must_be_confirmed < today:
                objects_to_confirm.append(obj)

        return objects_to_confirm
