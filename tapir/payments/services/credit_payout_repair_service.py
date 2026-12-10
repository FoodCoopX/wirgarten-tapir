from dataclasses import dataclass

from tapir.payments.models import MemberCredit
from tapir.payments.services.credit_payout_service import CreditPayoutService


@dataclass(frozen=True)
class CreditPayoutRepairResult:
    missing: int
    repaired: int


class CreditPayoutRepairService:
    """Recreates the payout payment that a credit is missing."""

    @classmethod
    def repair_missing_payouts(
        cls, dry_run: bool, cache: dict
    ) -> CreditPayoutRepairResult:
        open_credits = list(
            MemberCredit.objects.filter(
                payout_payment__isnull=True,
                settled_on__isnull=True,
            ).order_by("created_at", "id")
        )
        if dry_run:
            return CreditPayoutRepairResult(missing=len(open_credits), repaired=0)

        repaired = 0
        for credit in open_credits:
            payout = CreditPayoutService.create_payout(credit=credit, cache=cache)
            if payout is not None:
                repaired += 1
        return CreditPayoutRepairResult(missing=len(open_credits), repaired=repaired)
