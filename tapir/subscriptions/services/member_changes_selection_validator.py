import datetime

from django.core.exceptions import ValidationError

from tapir.subscriptions.services.unconfirmed_changes_provider import (
    MemberPendingChanges,
    UnconfirmedChangesProvider,
)
from tapir.wirgarten.models import Member
from tapir.wirgarten.utils import get_today


class MemberChangesSelectionValidator:
    @classmethod
    def validate_fingerprints(
        cls,
        selected_fingerprints: dict[str, str],
        pending_changes_by_member: dict[str, MemberPendingChanges],
    ):
        if not set(selected_fingerprints.keys()).issubset(
            pending_changes_by_member.keys()
        ):
            raise ValidationError(
                "Für mindestens ein ausgewähltes Mitglied gibt es keine offenen Änderungen mehr. "
                "Bitte die Liste neu laden und erneut prüfen."
            )

        members_with_outdated_selection = [
            pending_changes_by_member[member_id].member
            for member_id, fingerprint in selected_fingerprints.items()
            if UnconfirmedChangesProvider.build_fingerprint(
                pending_changes_by_member[member_id]
            )
            != fingerprint
        ]
        if len(members_with_outdated_selection) > 0:
            raise ValidationError(
                "Die offenen Änderungen folgender Mitglieder haben sich in der Zwischenzeit geändert: "
                f"{cls._format_members(members_with_outdated_selection)}. "
                "Bitte die Liste neu laden und erneut prüfen."
            )

    @classmethod
    def validate_revocable(
        cls, pending_changes: list[MemberPendingChanges], cache: dict
    ):
        members_with_cancellations = [
            changes.member
            for changes in pending_changes
            if len(changes.subscription_cancellations) > 0
            or len(changes.subscription_deletions) > 0
        ]
        if len(members_with_cancellations) > 0:
            raise ValidationError(
                "Kündigungen und Vertragsänderungen können nicht widerrufen werden. "
                f"Betroffene Mitglieder: {cls._format_members(members_with_cancellations)}"
            )

        today = get_today(cache=cache)
        members_with_started_items = [
            changes.member
            for changes in pending_changes
            if cls._has_started_items(changes=changes, today=today)
        ]
        if len(members_with_started_items) > 0:
            raise ValidationError(
                "Nur zukünftige Zeichnungen können widerrufen werden. "
                f"Betroffene Mitglieder: {cls._format_members(members_with_started_items)}"
            )

    @staticmethod
    def _has_started_items(changes: MemberPendingChanges, today: datetime.date) -> bool:
        started_creations = [
            subscription
            for subscription in changes.subscription_creations
            if subscription.start_date <= today
        ]
        started_share_purchases = [
            share_purchase
            for share_purchase in changes.share_purchases
            if share_purchase.valid_at <= today
        ]
        started_contributions = [
            contribution
            for contribution in changes.solidarity_contributions
            if contribution.start_date <= today
        ]
        return (
            len(started_creations) > 0
            or len(started_share_purchases) > 0
            or len(started_contributions) > 0
        )

    @staticmethod
    def _format_members(members: list[Member]) -> str:
        return ", ".join(
            f"{member.first_name} {member.last_name} #{member.member_no}"
            for member in members
        )
