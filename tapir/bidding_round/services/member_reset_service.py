from django.core.exceptions import ValidationError
from django.db import transaction

from tapir.bidding_round.models import (
    BiddingRound,
    BiddingRoundCreatedSubscription,
    BiddingRoundMemberResetLogEntry,
    BiddingRoundMemberSoliChange,
)
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.wirgarten.models import MandateReference, Member, Subscription


class MemberResetService:
    """Resets the state a round applied to one or more members for the next season.

    The reset is deliberately destructive: the round's contracts are deleted and
    the admin recreates them afterwards. Nothing is snapshotted or restored except
    the member's solidarity contribution, which is tracked per member on
    :class:`BiddingRoundMemberSoliChange`. Only members the round actually handled
    (a created contract link or a recorded soli change) are reset; explicitly
    selected members without round state are reported as skipped.

    The reason is mandatory and written into the audit log next to what the reset
    deleted or reverted. A full reset ("everyone handled by the round") returns an
    empty result list when no handled members are left, so it is idempotent.
    """

    @classmethod
    def handled_member_ids(cls, bidding_round: BiddingRound) -> set[str]:
        link_member_ids = set(
            BiddingRoundCreatedSubscription.objects.filter(
                round=bidding_round
            ).values_list("subscription__member_id", flat=True)
        )
        soli_change_member_ids = set(
            BiddingRoundMemberSoliChange.objects.filter(
                round=bidding_round
            ).values_list("member_id", flat=True)
        )
        return link_member_ids | soli_change_member_ids

    @classmethod
    def member_handled(cls, bidding_round: BiddingRound, member: Member) -> bool:
        return (
            BiddingRoundCreatedSubscription.objects.filter(
                round=bidding_round, subscription__member_id=member.id
            ).exists()
            or BiddingRoundMemberSoliChange.objects.filter(
                round=bidding_round, member_id=member.id
            ).exists()
        )

    @classmethod
    def round_has_applied_state(cls, bidding_round: BiddingRound) -> bool:
        return (
            BiddingRoundCreatedSubscription.objects.filter(round=bidding_round).exists()
            or BiddingRoundMemberSoliChange.objects.filter(round=bidding_round).exists()
        )

    @classmethod
    @transaction.atomic
    def reset_members(
        cls,
        bidding_round: BiddingRound,
        actor,
        reason: str,
        cache: dict,
        member_ids: list[str] | None = None,
    ) -> list[dict]:
        if not reason.strip():
            raise ValidationError(
                "Für eine Zurücksetzung ist eine Begründung erforderlich."
            )
        selected_member_ids = (
            {str(member_id) for member_id in member_ids}
            if member_ids is not None
            else None
        )

        with transaction.atomic():
            locked_round = BiddingRound.objects.select_for_update().get(
                pk=bidding_round.pk
            )
            handled, skipped = cls._load_handled_members(
                locked_round, selected_member_ids
            )
            results = [
                cls._reset_member(locked_round, member, actor, reason, cache)
                for member in handled
            ]
            results.extend(skipped)
            cls._clear_contracts_created_at(locked_round)
        return results

    @classmethod
    def _load_handled_members(cls, locked_round, selected_member_ids):
        handled_queryset = Member.objects.filter(
            id__in=cls.handled_member_ids(locked_round)
        ).order_by("id")
        if selected_member_ids is None:
            return list(handled_queryset), []
        handled = list(handled_queryset.filter(id__in=selected_member_ids))
        handled_ids = {member.id for member in handled}
        # Nonexistent ids are dropped silently; real, untouched members are skipped.
        skipped = [
            cls._result(member, state="skipped")
            for member in Member.objects.filter(id__in=selected_member_ids).order_by(
                "id"
            )
            if member.id not in handled_ids
        ]
        return handled, skipped

    @classmethod
    def _reset_member(
        cls,
        locked_round: BiddingRound,
        member: Member,
        actor,
        reason: str,
        cache: dict,
    ) -> dict:
        deleted_subscriptions = 0
        for link in BiddingRoundCreatedSubscription.objects.filter(
            round=locked_round, subscription__member_id=member.id
        ).select_related("subscription"):
            link.subscription.delete()
            deleted_subscriptions += 1

        contribution_reverted = False
        soli_change = BiddingRoundMemberSoliChange.objects.filter(
            round=locked_round, member_id=member.id
        ).first()
        if soli_change is not None:
            previous_contribution = None
            if soli_change.previous_contribution_id is not None:
                previous_contribution = SolidarityContribution.objects.filter(
                    pk=soli_change.previous_contribution_id
                ).first()
            if previous_contribution is not None:
                previous_contribution.end_date = soli_change.previous_end_date
                previous_contribution.cancellation_ts = (
                    soli_change.previous_cancellation_ts
                )
                previous_contribution.save(
                    update_fields=["end_date", "cancellation_ts", "updated_at"]
                )
            # Deleting the created contribution removes the soli change via its
            # ``created_contribution`` FK cascade.
            soli_change.created_contribution.delete()
            contribution_reverted = True

        cls._delete_orphan_mandate_refs(member.id)
        BiddingRoundMemberResetLogEntry().populate(
            actor=actor,
            user=member,
            round_name=locked_round.name,
            subscriptions_deleted=deleted_subscriptions,
            contribution_reverted=contribution_reverted,
            reason=reason,
        ).save()
        return cls._result(
            member,
            state="resetted",
            subscriptions_deleted=deleted_subscriptions,
            contribution_reverted=contribution_reverted,
        )

    @classmethod
    def _delete_orphan_mandate_refs(cls, member_id: str) -> None:
        mandate_ref_ids = list(
            MandateReference.objects.filter(member_id=member_id).values_list(
                "ref", flat=True
            )
        )
        if not mandate_ref_ids:
            return
        used = set(
            Subscription.objects.filter(mandate_ref_id__in=mandate_ref_ids).values_list(
                "mandate_ref_id", flat=True
            )
        )
        MandateReference.objects.filter(
            ref__in=mandate_ref_ids, member_id=member_id
        ).exclude(ref__in=used).delete()

    @classmethod
    def _clear_contracts_created_at(cls, locked_round: BiddingRound) -> None:
        if (
            locked_round.contracts_created_at is not None
            and not cls.round_has_applied_state(locked_round)
        ):
            locked_round.contracts_created_at = None
            locked_round.save(update_fields=["contracts_created_at", "updated_at"])

    @staticmethod
    def _result(
        member: Member,
        state: str,
        subscriptions_deleted=0,
        contribution_reverted=False,
    ) -> dict:
        return {
            "member_id": member.id,
            "member_name": str(member),
            "state": state,
            "subscriptions_deleted": subscriptions_deleted,
            "contribution_reverted": contribution_reverted,
        }
