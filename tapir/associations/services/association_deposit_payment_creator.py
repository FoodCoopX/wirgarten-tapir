import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from tapir.accounts.models import TapirUser
from tapir.associations.models import (
    AssociationDepositTransaction,
    AssociationDepositAgreedLogEntry,
    AssociationMembership,
    AssociationMembershipUpdatedLogEntry,
)
from tapir.associations.services.association_deposit_amount_validator import (
    AssociationDepositAmountValidator,
)
from tapir.payments.config import PAYMENT_TYPE_ASSOCIATION_DEPOSIT
from tapir.payments.services.mandate_reference_provider import MandateReferenceProvider
from tapir.payments.services.payment_due_date_calculator import PaymentDueDateCalculator
from tapir.log.util import freeze_for_log
from tapir.wirgarten.models import Member, Payment
from tapir.wirgarten.utils import get_now


class AssociationDepositPaymentCreator:
    @staticmethod
    def clear_agreement_requests(member: Member, actor: TapirUser | None) -> None:
        memberships = AssociationMembership.objects.filter(
            member=member, deposit_agreement_requested_at__isnull=False
        )
        for membership in memberships:
            before_changes = freeze_for_log(membership)
            membership.deposit_agreement_requested_at = None
            membership.save(update_fields=["deposit_agreement_requested_at"])
            AssociationMembershipUpdatedLogEntry().populate(
                old_frozen=before_changes,
                new_model=membership,
                actor=actor,
                user=member,
            ).save()

    @staticmethod
    def validate_payment(member: Member, amount: Decimal, cache: dict) -> None:
        AssociationDepositAmountValidator.validate_positive_amount(amount)
        if member.sepa_consent is None or member.sepa_consent > get_now(cache=cache):
            raise ValidationError(
                "Für den Einzug ist eine gültige SEPA-Zustimmung erforderlich."
            )

    @staticmethod
    @transaction.atomic
    def create_deposit_and_payment(
        member: Member,
        amount: Decimal,
        start_date: datetime.date,
        actor: TapirUser | None,
        cache: dict,
    ) -> Payment:
        deposit_transaction = AssociationDepositTransaction.objects.create(
            member=member,
            transaction_type=AssociationDepositTransaction.Type.SUBSCRIPTION,
            amount=amount,
            valid_at=start_date,
        )
        payment = AssociationDepositPaymentCreator.create_payment_for_transaction(
            deposit_transaction=deposit_transaction, start_date=start_date, cache=cache
        )
        AssociationDepositAgreedLogEntry(amount=amount).populate(
            actor=actor, user=member
        ).save()
        AssociationDepositPaymentCreator.clear_agreement_requests(
            member=member, actor=actor
        )
        return payment

    @staticmethod
    def create_payment_for_transaction(
        deposit_transaction: AssociationDepositTransaction,
        start_date: datetime.date,
        cache: dict,
    ) -> Payment:
        mandate = MandateReferenceProvider.get_or_create_mandate_reference(
            member=deposit_transaction.member, cache=cache
        )
        due_date = PaymentDueDateCalculator.get_first_due_date_on_or_after(
            earliest_date=start_date, cache=cache
        )
        return Payment.objects.create(
            association_deposit_transaction=deposit_transaction,
            due_date=due_date,
            mandate_ref=mandate,
            amount=deposit_transaction.amount,
            type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT,
        )
