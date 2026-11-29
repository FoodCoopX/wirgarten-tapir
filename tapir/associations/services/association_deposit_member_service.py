from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Sum

from tapir.accounts.models import TapirUser
from tapir.associations.models import (
    AssociationDepositTransaction,
    AssociationMembership,
)
from tapir.associations.services.association_deposit_collection_service import (
    AssociationDepositCollectionService,
)
from tapir.associations.services.association_deposit_amount_validator import (
    AssociationDepositAmountValidator,
)
from tapir.associations.services.association_deposit_payment_creator import (
    AssociationDepositPaymentCreator,
)
from tapir.associations.services.association_deposit_settings import (
    association_deposits_enabled,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_now, get_today


class AssociationDepositMemberService:
    @staticmethod
    def get_amount(member: Member) -> Decimal:
        return AssociationDepositTransaction.objects.filter(member=member).aggregate(
            amount=Sum("amount", default=Decimal("0"))
        )["amount"]

    @classmethod
    def get_details(cls, member: Member, actor: TapirUser, cache: dict) -> dict:
        amount = cls.get_amount(member=member)
        agreement_requested = AssociationMembership.objects.filter(
            member=member, deposit_agreement_requested_at__isnull=False
        ).exists()
        is_admin = actor.has_perm(Permission.Accounts.MANAGE)
        collectable_amount = AssociationDepositCollectionService.get_collectable_amount(
            member=member
        )
        can_pay = (
            association_deposits_enabled(cache)
            and member.sepa_consent is not None
            and member.sepa_consent <= get_now(cache=cache)
        )
        return {
            "name": get_parameter_value(
                ParameterKeys.ASSOCIATION_DEPOSIT_NAME, cache=cache
            ),
            "amount": amount,
            "agreement_requested": agreement_requested,
            "can_increase": (
                amount > 0 or (amount == 0 and is_admin and agreement_requested)
            )
            and can_pay
            and AssociationMembership.objects.filter(member=member)
            .active_at(get_today(cache=cache))
            .exists()
            and (
                is_admin
                or get_parameter_value(
                    ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_MEMBER_INCREASE, cache=cache
                )
            ),
            "collectable_amount": collectable_amount,
            "can_collect": is_admin and can_pay and collectable_amount > 0,
            "minimum": get_parameter_value(
                ParameterKeys.ASSOCIATION_DEPOSIT_MINIMUM, cache=cache
            ),
            "increment": get_parameter_value(
                ParameterKeys.ASSOCIATION_DEPOSIT_INCREMENT, cache=cache
            ),
        }

    @classmethod
    def validate_increase(
        cls, member: Member, total_amount: Decimal, actor: TapirUser, cache: dict
    ) -> Decimal:
        if not association_deposits_enabled(cache):
            raise ValidationError("Vereinseinlagen sind nicht aktiviert.")
        if (
            not AssociationMembership.objects.filter(member=member)
            .active_at(get_today(cache=cache))
            .exists()
        ):
            raise ValidationError("Eine aktive Vereinsmitgliedschaft ist erforderlich.")
        current_amount = cls.get_amount(member=member)
        first_agreement = (
            current_amount == 0
            and actor.has_perm(Permission.Accounts.MANAGE)
            and AssociationMembership.objects.filter(
                member=member, deposit_agreement_requested_at__isnull=False
            ).exists()
        )
        if (
            current_amount <= 0 and not first_agreement
        ) or total_amount <= current_amount:
            raise ValidationError(
                "Eine bestehende Einlage kann hier nur erhöht werden."
            )
        if first_agreement:
            AssociationDepositAmountValidator.validate_positive_amount(
                amount=total_amount
            )
        else:
            AssociationDepositAmountValidator.validate_regular_deposit_amount(
                amount=total_amount, cache=cache
            )
        increase = total_amount - current_amount
        AssociationDepositPaymentCreator.validate_payment(
            member=member, amount=increase, cache=cache
        )
        return increase
