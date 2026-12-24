import datetime
from dataclasses import asdict
from decimal import Decimal

from tapir.configuration.parameter import get_parameter_value
from tapir.core.config import LEGAL_STATUS_COOPERATIVE
from tapir.deliveries.config import DELIVERY_DONATION_MODE_DISABLED
from tapir.deliveries.services.joker_wording_service import JokerWordingService
from tapir.deliveries.services.partial_month_calculation_mode_decider import (
    PartialMonthCalculationModeDecider,
)
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.wirgarten.constants import CUSTOM_CYCLE, NO_DELIVERY
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_today


class PaymentsHelpTextSettingsBuilder:
    @classmethod
    def build_settings(cls, member: Member, cache: dict) -> dict:
        today = get_today(cache=cache)
        return {
            "payment_due_day": get_parameter_value(
                key=ParameterKeys.PAYMENT_DUE_DAY, cache=cache
            ),
            "payment_rhythm": MemberPaymentRhythmService.get_member_payment_rhythm(
                member=member, reference_date=today, cache=cache
            ),
            "partial_month_proportional_mode_active": PartialMonthCalculationModeDecider.is_proportional_mode_active(
                first_of_month=today.replace(day=1), cache=cache
            ),
            "partial_month_proportional_start_date": get_parameter_value(
                key=ParameterKeys.PAYMENT_PARTIAL_MONTH_PROPORTIONAL_START_DATE,
                cache=cache,
            ),
            "joker_credits_enabled": get_parameter_value(
                key=ParameterKeys.JOKERS_ENABLED, cache=cache
            )
            and get_parameter_value(
                key=ParameterKeys.JOKERS_CREATE_MEMBER_CREDITS, cache=cache
            ),
            "joker_wording": asdict(JokerWordingService.get_wording(cache=cache)),
            "delivery_donation_enabled": get_parameter_value(
                key=ParameterKeys.DELIVERY_DONATION_MODE, cache=cache
            )
            != DELIVERY_DONATION_MODE_DISABLED,
            "export_exclusion_enabled": get_parameter_value(
                key=ParameterKeys.PAYMENT_EXPORT_EXCLUSION_ENABLED, cache=cache
            ),
            "contact_email": get_parameter_value(
                key=ParameterKeys.SITE_EMAIL, cache=cache
            ),
            "legal_status": get_parameter_value(
                key=ParameterKeys.ORGANISATION_LEGAL_STATUS, cache=cache
            ),
            "association_fee_waived_with_products": get_parameter_value(
                key=ParameterKeys.ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS,
                cache=cache,
            ),
            "coop_share_instalment_amount": cls._get_coop_share_instalment_amount(
                cache=cache
            ),
            "product_types_priced_per_delivery": cls._get_product_type_names_of_current_and_future_subscriptions(
                member=member, delivery_cycle=CUSTOM_CYCLE[0], today=today, cache=cache
            ),
            "product_types_without_delivery": cls._get_product_type_names_of_current_and_future_subscriptions(
                member=member, delivery_cycle=NO_DELIVERY[0], today=today, cache=cache
            ),
        }

    @classmethod
    def _get_coop_share_instalment_amount(cls, cache: dict) -> Decimal | None:
        if get_parameter_value(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, cache=cache
        ) != LEGAL_STATUS_COOPERATIVE or not get_parameter_value(
            key=ParameterKeys.COOP_SHARES_INSTALMENTS_ENABLED, cache=cache
        ):
            return None
        return get_parameter_value(
            key=ParameterKeys.COOP_SHARES_INSTALMENT_AMOUNT, cache=cache
        )

    @classmethod
    def _get_product_type_names_of_current_and_future_subscriptions(
        cls, member: Member, delivery_cycle: str, today: datetime.date, cache: dict
    ) -> list[str]:
        return sorted(
            {
                subscription.product.type.name
                for subscription in TapirCache.get_active_and_future_subscriptions_by_member_id(
                    cache=cache, reference_date=today
                ).get(
                    member.id, []
                )
                if subscription.product.type.delivery_cycle == delivery_cycle
            }
        )
