from tapir.accounts.models import TapirUser
from tapir.coop.models import CoopSharesRevokedLogEntry
from tapir.solidarity_contribution.models import (
    SolidarityContribution,
    SolidarityContributionChangedLogEntry,
)
from tapir.subscriptions.models import SubscriptionsRevokedLogEntry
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
    Payment,
    WaitingListEntry,
    WaitingListProductWish,
)
from tapir.wirgarten.utils import get_now, format_date


class PendingChangesDecisionManager:
    @classmethod
    def confirm(cls, pending_changes: list[MemberPendingChanges], cache: dict):
        cls._mark_as_confirmed(pending_changes=pending_changes, cache=cache)
        cls._send_confirmation_mails(pending_changes=pending_changes)

    @classmethod
    def revoke(
        cls,
        pending_changes: list[MemberPendingChanges],
        put_on_waiting_list: bool,
        actor: TapirUser,
        cache: dict,
    ):
        if not put_on_waiting_list:
            cls._send_revocation_mails(pending_changes=pending_changes)

        cls._delete_revoked_items(pending_changes=pending_changes)

        for changes in pending_changes:
            cls._create_revocation_log_entries(changes=changes, actor=actor)
            if put_on_waiting_list:
                cls._create_waiting_list_entry_if_necessary(
                    changes=changes, cache=cache
                )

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

    @staticmethod
    def _send_revocation_mails(pending_changes: list[MemberPendingChanges]):
        PendingChangesDecisionMailSender.send_revocation_mails(
            subscriptions=[
                subscription
                for changes in pending_changes
                for subscription in changes.subscription_creations
            ],
            share_transactions=[
                share_purchase
                for changes in pending_changes
                for share_purchase in changes.share_purchases
            ],
            solidarity_contributions=[
                contribution
                for changes in pending_changes
                for contribution in changes.solidarity_contributions
            ],
        )

    @staticmethod
    def _delete_revoked_items(pending_changes: list[MemberPendingChanges]):
        share_purchase_ids = [
            share_purchase.id
            for changes in pending_changes
            for share_purchase in changes.share_purchases
        ]
        Payment.objects.filter(
            coop_share_transaction_id__in=share_purchase_ids, transaction__isnull=True
        ).delete()
        CoopShareTransaction.objects.filter(id__in=share_purchase_ids).delete()

        Subscription.objects.filter(
            id__in=[
                subscription.id
                for changes in pending_changes
                for subscription in changes.subscription_creations
            ]
        ).delete()

        SolidarityContribution.objects.filter(
            id__in=[
                contribution.id
                for changes in pending_changes
                for contribution in changes.solidarity_contributions
            ]
        ).delete()

    @staticmethod
    def _create_revocation_log_entries(changes: MemberPendingChanges, actor: TapirUser):
        if len(changes.subscription_creations) > 0:
            SubscriptionsRevokedLogEntry().populate_subscriptions(
                subscriptions=changes.subscription_creations,
                actor=actor,
                user=changes.member,
            ).save()

        if len(changes.share_purchases) > 0:
            CoopSharesRevokedLogEntry().populate_transactions(
                coop_share_transactions=changes.share_purchases,
                actor=actor,
                user=changes.member,
            ).save()

        for contribution in changes.solidarity_contributions:
            SolidarityContributionChangedLogEntry().populate_solidarity_contribution(
                actor=actor,
                user=changes.member,
                old_contribution=contribution,
                new_contribution=None,
            ).save()

    @staticmethod
    def _create_waiting_list_entry_if_necessary(
        changes: MemberPendingChanges, cache: dict
    ):
        if (
            len(changes.subscription_creations) == 0
            and len(changes.share_purchases) == 0
        ):
            return

        member = changes.member
        waiting_list_entry = WaitingListEntry.objects.create(
            member=member,
            comment=f"Erzeugt von einem Widerruf am {format_date(get_now(cache=cache))}",
            number_of_coop_shares=sum(
                share_purchase.quantity for share_purchase in changes.share_purchases
            ),
            first_name=member.first_name,
            last_name=member.last_name,
            phone_number=member.phone_number,
            email=member.email,
            privacy_consent=get_now(cache=cache),
        )

        WaitingListProductWish.objects.bulk_create(
            [
                WaitingListProductWish(
                    waiting_list_entry=waiting_list_entry,
                    product_id=subscription.product_id,
                    quantity=subscription.quantity,
                )
                for subscription in changes.subscription_creations
            ]
        )
