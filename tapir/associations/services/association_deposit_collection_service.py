from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet, Sum

from tapir.accounts.models import TapirUser
from tapir.associations.models import AssociationDepositTransaction
from tapir.associations.services.association_deposit_payment_creator import (
    AssociationDepositPaymentCreator,
)
from tapir.associations.services.association_deposit_settings import (
    association_deposits_enabled,
)
from tapir.log.models import TextLogEntry
from tapir.wirgarten.models import Member, Payment
from tapir.wirgarten.utils import format_currency, get_today


class AssociationDepositCollectionService:
    @staticmethod
    def _get_transactions(member: Member) -> QuerySet[AssociationDepositTransaction]:
        return AssociationDepositTransaction.objects.filter(
            member=member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT_OUTSTANDING,
            payments__isnull=True,
        )

    @classmethod
    def get_collectable_amount(cls, member: Member) -> Decimal:
        return cls._get_transactions(member=member).aggregate(
            amount=Sum("amount", default=Decimal("0"))
        )["amount"]

    @classmethod
    def validate_collection(cls, member: Member, amount: Decimal, cache: dict) -> None:
        if not association_deposits_enabled(cache):
            raise ValidationError("Vereinseinlagen sind nicht aktiviert.")
        if amount <= 0 or amount != cls.get_collectable_amount(member=member):
            raise ValidationError(
                "Der offene Einzugsbetrag hat sich geändert. Bitte lade die Mitgliedsdaten neu."
            )
        AssociationDepositPaymentCreator.validate_payment(
            member=member, amount=amount, cache=cache
        )

    @classmethod
    @transaction.atomic
    def create_payments(
        cls, member: Member, actor: TapirUser, cache: dict
    ) -> list[Payment]:
        payments = [
            AssociationDepositPaymentCreator.create_payment_for_transaction(
                deposit_transaction=deposit,
                start_date=get_today(cache=cache),
                cache=cache,
            )
            for deposit in cls._get_transactions(member=member)
        ]
        if payments:
            total = sum((payment.amount for payment in payments), start=Decimal("0"))
            TextLogEntry().populate(
                user=member,
                actor=actor,
                text=f"Vereinseinlage: {format_currency(total)} € zum einmaligen Einzug vorgemerkt.",
            ).save()
        return payments
