"""Business logic for member credits: change guards, update, delete and mark-paid.

Why a service and not the view: the payment list and its credit actions call the same logic, the
payout sync is a side effect of changing a credit, and the mark-paid operation is a transaction
across payments and log entries.
"""

from django.db import transaction
from django.utils import timezone

from tapir.payments.models import MemberCredit, MemberCreditSettledLogEntry
from tapir.wirgarten.models import Payment


class MemberCreditService:
    """Read-only inquiry plus the three mutating actions on a credit and its payout."""

    @staticmethod
    def can_be_changed(credit: MemberCredit) -> bool:
        """An exported payout, a credit note or a paid payout freezes the credit."""
        if credit.invoice_items.exists():
            return False
        payout = credit.payout_payment
        if payout is None:
            return True
        return (
            payout.status == Payment.PaymentStatus.OPEN
            and payout.transaction_id is None
        )

    @staticmethod
    @transaction.atomic
    def update(
        credit: MemberCredit,
        due_date,
        amount,
        purpose,
        comment,
    ) -> None:
        """Change the credit and keep its open payout in sync."""
        credit.due_date = due_date
        credit.amount = amount
        credit.purpose = purpose
        credit.comment = comment
        credit.save()

        payout = credit.payout_payment
        if payout is not None:
            payout.amount = -credit.amount
            payout.due_date = credit.due_date
            payout.save(update_fields=["amount", "due_date", "updated_at"])

    @staticmethod
    @transaction.atomic
    def delete(credit: MemberCredit) -> None:
        """Delete the credit and its payout."""
        payout = credit.payout_payment
        if payout is not None:
            payout.delete()
        credit.delete()

    @staticmethod
    @transaction.atomic
    def mark_paid(credits: list[MemberCredit], actor) -> int:
        """Set the payout of every credit to PAID, record the log entry, return the count."""
        paid_on = timezone.localdate()
        count = 0
        for credit in credits:
            payout = credit.payout_payment
            payout.status = Payment.PaymentStatus.PAID
            payout.paid_on = paid_on
            payout.save(update_fields=["status", "paid_on", "updated_at"])
            MemberCreditSettledLogEntry().populate(
                model=credit, user=credit.member, actor=actor
            ).save()
            count += 1
        return count
