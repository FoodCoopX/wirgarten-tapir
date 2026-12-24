from tapir.configuration.parameter import get_parameter_value
from tapir.deliveries.config import DELIVERY_DONATION_MODE_ONLY_AFTER_JOKERS
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.constants import NO_DELIVERY
from tapir.wirgarten.parameter_keys import ParameterKeys


class JokerExplanationSettingsBuilder:
    @classmethod
    def build_settings(cls, cache: dict) -> dict:
        return {
            "joker_credits_enabled": get_parameter_value(
                key=ParameterKeys.JOKERS_CREATE_MEMBER_CREDITS, cache=cache
            ),
            "donations_only_after_jokers": get_parameter_value(
                key=ParameterKeys.JOKERS_ENABLED, cache=cache
            )
            and get_parameter_value(
                key=ParameterKeys.DELIVERY_DONATION_MODE, cache=cache
            )
            == DELIVERY_DONATION_MODE_ONLY_AFTER_JOKERS,
            "limited_to_product_types": cls.get_product_type_names_if_limited(
                cache=cache
            ),
        }

    @classmethod
    def get_product_type_names_if_limited(cls, cache: dict) -> list[str]:
        """The product types that jokers and donations apply to, empty if they apply to all delivered ones."""
        delivered_product_types = [
            product_type
            for product_type in TapirCache.get_all_product_types(cache=cache)
            if product_type.delivery_cycle != NO_DELIVERY[0]
        ]
        affected_product_types = [
            product_type
            for product_type in delivered_product_types
            if product_type.is_affected_by_jokers
        ]
        if len(affected_product_types) == len(delivered_product_types):
            return []
        return sorted(product_type.name for product_type in affected_product_types)
