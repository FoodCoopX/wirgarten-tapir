import hashlib
from dataclasses import dataclass, field

from django.db.models import QuerySet

from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.wirgarten.models import (
    Subscription,
    SubscriptionChangeLogEntry,
    CoopShareTransaction,
    Member,
)


@dataclass
class MemberPendingChanges:
    member: Member
    subscription_creations: list[Subscription] = field(default_factory=list)
    subscription_cancellations: list[Subscription] = field(default_factory=list)
    subscription_deletions: list[SubscriptionChangeLogEntry] = field(
        default_factory=list
    )
    share_purchases: list[CoopShareTransaction] = field(default_factory=list)
    solidarity_contributions: list[SolidarityContribution] = field(default_factory=list)


class UnconfirmedChangesProvider:
    @classmethod
    def get_unconfirmed_cancellations(cls) -> QuerySet[Subscription]:
        return Subscription.objects.filter(
            cancellation_ts__isnull=False,
            cancellation_admin_confirmed__isnull=True,
        )

    @classmethod
    def get_unconfirmed_creations(cls) -> QuerySet[Subscription]:
        return Subscription.objects.filter(
            admin_confirmed__isnull=True,
            cancellation_ts__isnull=True,
        )

    @classmethod
    def get_unconfirmed_deletions(cls) -> QuerySet[SubscriptionChangeLogEntry]:
        return SubscriptionChangeLogEntry.objects.filter(
            admin_confirmed__isnull=True,
            change_type=SubscriptionChangeLogEntry.SubscriptionChangeLogEntryType.CANCELLED,
        )

    @classmethod
    def get_unconfirmed_share_purchases(cls) -> QuerySet[CoopShareTransaction]:
        return CoopShareTransaction.objects.filter(
            admin_confirmed__isnull=True,
            transaction_type=CoopShareTransaction.CoopShareTransactionType.PURCHASE,
        )

    @classmethod
    def get_unconfirmed_solidarity_contributions(
        cls,
    ) -> QuerySet[SolidarityContribution]:
        return SolidarityContribution.objects.filter(admin_confirmed__isnull=True)

    @classmethod
    def get_pending_changes_by_member(
        cls, member_ids: set[str] | None
    ) -> dict[str, MemberPendingChanges]:
        pending_changes_by_member: dict[str, MemberPendingChanges] = {}

        creations = cls.get_unconfirmed_creations().select_related(
            "member", "product__type"
        )
        if member_ids is not None:
            creations = creations.filter(member_id__in=member_ids)
        for subscription in creations:
            cls._get_or_create_pending_changes(
                pending_changes_by_member=pending_changes_by_member,
                member=subscription.member,
            ).subscription_creations.append(subscription)

        cancellations = cls.get_unconfirmed_cancellations().select_related(
            "member", "product__type"
        )
        if member_ids is not None:
            cancellations = cancellations.filter(member_id__in=member_ids)
        for subscription in cancellations:
            cls._get_or_create_pending_changes(
                pending_changes_by_member=pending_changes_by_member,
                member=subscription.member,
            ).subscription_cancellations.append(subscription)

        deletions = cls.get_unconfirmed_deletions().select_related("user__member")
        if member_ids is not None:
            deletions = deletions.filter(user_id__in=member_ids)
        for log_entry in deletions:
            cls._get_or_create_pending_changes(
                pending_changes_by_member=pending_changes_by_member,
                member=log_entry.user.member,
            ).subscription_deletions.append(log_entry)

        share_purchases = cls.get_unconfirmed_share_purchases().select_related("member")
        if member_ids is not None:
            share_purchases = share_purchases.filter(member_id__in=member_ids)
        for share_purchase in share_purchases:
            cls._get_or_create_pending_changes(
                pending_changes_by_member=pending_changes_by_member,
                member=share_purchase.member,
            ).share_purchases.append(share_purchase)

        contributions = cls.get_unconfirmed_solidarity_contributions().select_related(
            "member"
        )
        if member_ids is not None:
            contributions = contributions.filter(member_id__in=member_ids)
        for contribution in contributions:
            cls._get_or_create_pending_changes(
                pending_changes_by_member=pending_changes_by_member,
                member=contribution.member,
            ).solidarity_contributions.append(contribution)

        return pending_changes_by_member

    @staticmethod
    def _get_or_create_pending_changes(
        pending_changes_by_member: dict[str, MemberPendingChanges], member: Member
    ) -> MemberPendingChanges:
        if member.id not in pending_changes_by_member:
            pending_changes_by_member[member.id] = MemberPendingChanges(member=member)
        return pending_changes_by_member[member.id]

    @classmethod
    def build_fingerprint(cls, changes: MemberPendingChanges) -> str:
        items = []
        for subscription in changes.subscription_creations:
            items.append(f"creation:{subscription.id}:{subscription.updated_at}")
        for subscription in changes.subscription_cancellations:
            items.append(f"cancellation:{subscription.id}:{subscription.updated_at}")
        for log_entry in changes.subscription_deletions:
            items.append(f"deletion:{log_entry.id}")
        for share_purchase in changes.share_purchases:
            items.append(
                f"share_purchase:{share_purchase.id}:{share_purchase.updated_at}"
            )
        for contribution in changes.solidarity_contributions:
            items.append(
                f"solidarity_contribution:{contribution.id}:{contribution.updated_at}"
            )

        fingerprint_input = "\n".join(sorted(items))
        return hashlib.sha256(fingerprint_input.encode()).hexdigest()

    @classmethod
    def get_number_of_members_with_pending_changes(cls) -> int:
        return (
            cls.get_unconfirmed_cancellations()
            .values("member_id")
            .union(
                cls.get_unconfirmed_creations().values("member_id"),
                cls.get_unconfirmed_deletions().values("user_id"),
                cls.get_unconfirmed_share_purchases().values("member_id"),
                cls.get_unconfirmed_solidarity_contributions().values("member_id"),
            )
            .count()
        )
