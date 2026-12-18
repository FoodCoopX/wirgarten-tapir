from django.db import transaction
from django.utils import timezone

from tapir.payments.config import PAYMENT_TYPE_CREDIT_PAYOUT
from tapir.payments.models import MemberCredit
from tapir.payments.services.mandate_reference_provider import (
    MandateReferenceProvider,
)
from tapir.wirgarten.models import Payment


class CreditPayoutService:
    """Finalizes a credit and creates the payment that pays it out to the member.

    The payout is a negative Payment of type ``Auszahlung``. It is monthly, tied to the credit's
    ``due_date`` and independent of the member's payment rhythm. One credit gets exactly one payout;
    the reverse relation ``MemberCredit.payout_payment`` is the idempotency key.
    """

    @classmethod
    def create_payout(cls, credit: MemberCredit, cache: dict) -> Payment | None:
        if credit.pk is None:
            raise ValueError(
                "The credit must be saved before its payout can be created."
            )

        with transaction.atomic():
            # Serialize concurrent payout attempts for the same credit; the row lock plus the
            # payout_payment OneToOne field is the idempotency boundary.
            MemberCredit.objects.select_for_update().get(pk=credit.pk)
            credit.refresh_from_db()
            return cls._create_payout_locked(credit=credit, cache=cache)

    @classmethod
    def _create_payout_locked(cls, credit: MemberCredit, cache: dict) -> Payment | None:
        if credit.payout_payment_id is not None:
            if credit.settled_on is None:
                credit.settled_on = timezone.now()
                credit.save(update_fields=["settled_on", "updated_at"])
            return credit.payout_payment

        # A credit that was settled before the payout feature was introduced was already offset
        # against a payment and must not be paid out a second time.
        if credit.settled_on is not None:
            return None

        mandate_ref = MandateReferenceProvider.get_or_create_mandate_reference(
            member=credit.member, cache=cache
        )
        payment = Payment.objects.create(
            mandate_ref=mandate_ref,
            amount=-credit.amount,
            due_date=credit.due_date,
            status=Payment.PaymentStatus.OPEN,
            type=PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        credit.payout_payment = payment
        credit.settled_on = timezone.now()
        credit.save(update_fields=["payout_payment", "settled_on", "updated_at"])
        return payment

    @classmethod
    def create_payouts(cls, credits: list[MemberCredit], cache: dict) -> list[Payment]:
        payouts = []
        for credit in credits:
            payout = cls.create_payout(credit=credit, cache=cache)
            if payout is not None:
                payouts.append(payout)
        return payouts
