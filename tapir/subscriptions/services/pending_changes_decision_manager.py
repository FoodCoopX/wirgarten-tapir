from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.subscriptions.services.pending_changes_decision_mail_sender import (
    PendingChangesDecisionMailSender,
)
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    MemberPendingChanges,
)
from tapir.wirgarten.models import (
    Subscription,
    SubscriptionChangeLogEntry,
    CoopShareTransaction,
)
from tapir.wirgarten.utils import get_now


class PendingChangesDecisionManager:
    @classmethod
    def confirm(cls, pending_changes: list[MemberPendingChanges], cache: dict):
        cls._mark_as_confirmed(pending_changes=pending_changes, cache=cache)
        cls._send_confirmation_mails(pending_changes=pending_changes)

    @staticmethod
    def _mark_as_confirmed(pending_changes: list[MemberPendingChanges], cache: dict):
        now = get_now(cache=cache)

        Subscription.objects.filter(
            id__in=[
                subscription.id
                for changes in pending_changes
                for subscription in changes.subscription_creations
            ]
        ).update(admin_confirmed=now)

        Subscription.objects.filter(
            id__in=[
                subscription.id
                for changes in pending_changes
                for subscription in changes.subscription_cancellations
            ]
        ).update(cancellation_admin_confirmed=now)

        SubscriptionChangeLogEntry.objects.filter(
            id__in=[
                log_entry.id
                for changes in pending_changes
                for log_entry in changes.subscription_deletions
            ]
        ).update(admin_confirmed=now)

        CoopShareTransaction.objects.filter(
            id__in=[
                share_purchase.id
                for changes in pending_changes
                for share_purchase in changes.share_purchases
            ]
        ).update(admin_confirmed=now)

        SolidarityContribution.objects.filter(
            id__in=[
                contribution.id
                for changes in pending_changes
                for contribution in changes.solidarity_contributions
            ]
        ).update(admin_confirmed=now)

    @staticmethod
    def _send_confirmation_mails(pending_changes: list[MemberPendingChanges]):
        PendingChangesDecisionMailSender.send_confirmation_mails(
            subscriptions=[
                subscription
                for changes in pending_changes
                for subscription in changes.subscription_creations
                if subscription.auto_confirmed is None
            ],
            share_transactions=[
                share_purchase
                for changes in pending_changes
                for share_purchase in changes.share_purchases
                if share_purchase.auto_confirmed is None
            ],
            solidarity_contributions=[
                contribution
                for changes in pending_changes
                for contribution in changes.solidarity_contributions
                if contribution.auto_confirmed is None
            ],
        )
