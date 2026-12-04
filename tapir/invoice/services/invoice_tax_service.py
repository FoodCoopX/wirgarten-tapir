"""Resolve the EN 16931 VAT segments of an invoice payment.

The invoice builder freezes one or more positions per payment. A payment can cover a period in
which the VAT treatment changes (a product rate changes, a member loses the last product contract,
...). This service turns a payment into homogeneous segments and keeps the amount allocation
exact: the sum of the segment amounts is always ``payment.amount``.

VAT categories:

* ``S`` standard rated: 7 %/19 %, from ``TaxRate`` (``TAX_RATE``) or the configured category.
* ``Z`` zero rated: taxable at 0 %, from a ``TaxRate`` of 0.
* ``E`` exempt: 0 %, needs an exemption reason (BT-120/121).
* ``O`` not subject to VAT: no rate; exclusive on a document.
"""

import datetime
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError

from tapir.configuration.parameter import get_parameter_value
from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.associations.config import (
    ASSOCIATION_MEMBERSHIP_TAX_CATEGORY_OUT_OF_SCOPE,
)
from tapir.invoice.config import (
    DELIVERY_CHARGE_TAX_CATEGORY_FOLLOW_PRODUCTS,
    DELIVERY_CHARGE_TAX_CATEGORY_OUT_OF_SCOPE,
    DELIVERY_CHARGE_TAX_CATEGORY_TAX_RATE,
    INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP,
    INVOICE_PURPOSE_COOP_SHARES,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
    INVOICE_PURPOSE_SOLIDARITY_WITHOUT_PRODUCT,
    INVOICE_TAX_CATEGORY_EXEMPT,
    INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
    INVOICE_TAX_CATEGORY_STANDARD,
    INVOICE_TAX_CATEGORY_ZERO_RATED,
    INVOICE_TAX_REGIME_SECTION_19,
    INVOICE_TAX_REGIME_SECTION_24,
    INVOICE_TAX_REGIME_STANDARD,
    OPTIONS_DELIVERY_CHARGE_TAX_CATEGORY,
    VATEX_EU_O,
)
from tapir.invoice.services.invoice_item_quantity import InvoiceItemQuantityService
from tapir.invoice.services.tax_rate_validator import validate_tax_rate_percent
from tapir.payments.config import (
    CREDIT_SOURCE_ADMIN,
    CREDIT_SOURCE_JOKER,
    PAYMENT_TYPE_COOP_SHARES,
)
from tapir.payments.services.month_payment_builder_association_membership import (
    MonthPaymentBuilderAssociationMembership,
)
from tapir.payments.services.month_payment_builder_delivery_charges import (
    MonthPaymentBuilderDeliveryCharges,
)
from tapir.payments.services.month_payment_builder_solidarity_contributions import (
    MonthPaymentBuilderSolidarityContributions,
)
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.pickup_locations.services.pickup_location_delivery_charge_service import (
    PickupLocationDeliveryChargeService,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_first_of_next_month, get_last_day_of_month
from tapir.wirgarten.constants import ProductTaxCategory
from tapir.wirgarten.models import Member, Payment, ProductType
from tapir.wirgarten.parameter_keys import ParameterKeys

TWO_PLACES = Decimal("0.01")

PRODUCT_CATEGORY_TAX_RATE = ProductTaxCategory.TAX_RATE
PRODUCT_CATEGORY_OUT_OF_SCOPE = ProductTaxCategory.OUT_OF_SCOPE
OUT_OF_SCOPE_NO_EXCHANGE_REASON = "Nicht steuerbar (kein Leistungsaustausch)"

ZERO_CATEGORY_OUT_OF_SCOPE = "O"
ZERO_CATEGORY_EXEMPT = "E"
ZERO_CATEGORY_STANDARD = "S"
ZERO_CATEGORY_VALUES = {
    ZERO_CATEGORY_OUT_OF_SCOPE,
    ZERO_CATEGORY_EXEMPT,
    ZERO_CATEGORY_STANDARD,
}

PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP = (
    MonthPaymentBuilderAssociationMembership.PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP
)
PAYMENT_TYPE_DELIVERY_CHARGE = (
    MonthPaymentBuilderDeliveryCharges.PAYMENT_TYPE_DELIVERY_CHARGE
)
PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION = (
    MonthPaymentBuilderSolidarityContributions.PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION
)


@dataclass(frozen=True)
class InvoiceTaxSegment:
    start: datetime.date
    end: datetime.date
    tax_category: str
    tax_rate: Decimal
    exemption_reason: str
    exemption_reason_code: str
    weight: Decimal


class InvoiceTaxService:
    """Tax rules of the invoice builder, kept in one place."""

    @classmethod
    def get_segments(
        cls, member: Member, payment: Payment, cache: dict
    ) -> list[InvoiceTaxSegment]:
        source = payment.type
        range_start, range_end = cls.get_tax_range(payment=payment)

        if (
            source
            == MonthPaymentBuilderAssociationMembership.PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP
        ):
            return [
                cls._get_value_segment(
                    value=cls.get_association_membership_category(
                        member=member, date=range_start, cache=cache
                    ),
                    range_start=range_start,
                    range_end=range_end,
                    cache=cache,
                    out_of_scope_reason="Nicht steuerbar (echter Mitgliedsbeitrag)",
                    weight=InvoiceItemQuantityService.get_number_of_months(
                        range_start, range_end
                    ),
                )
            ]
        if source == MonthPaymentBuilderDeliveryCharges.PAYMENT_TYPE_DELIVERY_CHARGE:
            return cls._get_delivery_charge_segments(
                member=member,
                payment=payment,
                range_start=range_start,
                range_end=range_end,
                cache=cache,
            )
        if (
            source
            == MonthPaymentBuilderSolidarityContributions.PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION
        ):
            return cls._get_solidarity_segments(
                member=member,
                payment=payment,
                range_start=range_start,
                range_end=range_end,
                cache=cache,
            )
        if source == PAYMENT_TYPE_COOP_SHARES:
            return [
                cls._get_configured_segment(
                    key=ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY,
                    range_start=range_start,
                    range_end=range_end,
                    cache=cache,
                    out_of_scope_reason="Nicht steuerbar (Einlage)",
                    weight=Decimal(1),
                )
            ]
        return cls._get_product_segments(
            member=member,
            source=source,
            range_start=range_start,
            range_end=range_end,
            cache=cache,
        )

    @classmethod
    def get_credit_segment(
        cls, member: Member, member_credit, cache: dict
    ) -> InvoiceTaxSegment:
        """A credit note stays one position; its rate is taken at the credit's month start."""
        date = member_credit.due_date
        range_start = date.replace(day=1)
        range_end = get_last_day_of_month(date)
        source = member_credit.source

        if (
            source
            == MonthPaymentBuilderAssociationMembership.PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP
        ):
            return cls._get_value_segment(
                value=cls.get_association_membership_category(
                    member=member, date=date, cache=cache
                ),
                range_start=range_start,
                range_end=range_end,
                cache=cache,
                out_of_scope_reason="Nicht steuerbar (echter Mitgliedsbeitrag)",
                weight=Decimal(1),
            )
        if source == PAYMENT_TYPE_COOP_SHARES:
            return cls._get_configured_segment(
                key=ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY,
                range_start=range_start,
                range_end=range_end,
                cache=cache,
                out_of_scope_reason="Nicht steuerbar (Einlage)",
                weight=Decimal(1),
            )

        regime = cls.get_tax_regime(cache=cache)
        try:
            product_type = cls._get_product_type_for_source(
                member=member,
                source=source,
                range_start=range_start,
                range_end=range_end,
                cache=cache,
                ignore_rate_check=regime == INVOICE_TAX_REGIME_SECTION_19,
            )
        except TapirImproperlyConfigured:
            product_type = None

        if product_type is not None:
            if cls.get_product_category(product_type) == PRODUCT_CATEGORY_OUT_OF_SCOPE:
                return cls._out_of_scope_segment(
                    start=range_start,
                    end=range_end,
                    reason=OUT_OF_SCOPE_NO_EXCHANGE_REASON,
                    weight=Decimal(1),
                )
            if regime == INVOICE_TAX_REGIME_SECTION_19:
                return cls._exempt_segment(
                    start=range_start, end=range_end, cache=cache, weight=Decimal(1)
                )
            rate = cls._get_rate(product_type=product_type, date=date, cache=cache)
            return cls._standard_segment(
                start=range_start, end=range_end, rate=rate, weight=Decimal(1)
            )

        if regime == INVOICE_TAX_REGIME_SECTION_19:
            return cls._exempt_segment(
                start=range_start, end=range_end, cache=cache, weight=Decimal(1)
            )
        rate = cls._get_highest_active_rate(member=member, date=date, cache=cache)
        return cls._standard_segment(
            start=range_start, end=range_end, rate=rate, weight=Decimal(1)
        )

    @classmethod
    def get_amount_shares(
        cls, amount_gross: Decimal, segments: list[InvoiceTaxSegment]
    ) -> list[tuple[InvoiceTaxSegment, Decimal]]:
        if len(segments) == 0 or amount_gross == 0:
            return []
        weights = [segment.weight for segment in segments]
        total_weight = sum(weights, Decimal(0))
        if total_weight == 0:
            weights = [Decimal(1) for _ in segments]
            total_weight = Decimal(len(segments))

        shares: list[tuple[InvoiceTaxSegment, Decimal]] = []
        allocated = Decimal(0)
        for index, (segment, weight) in enumerate(zip(segments, weights)):
            if index == len(segments) - 1:
                share = amount_gross - allocated
            else:
                share = (amount_gross * weight / total_weight).quantize(
                    TWO_PLACES, rounding=ROUND_HALF_UP
                )
                allocated += share
            shares.append((segment, share))
        return [(segment, share) for segment, share in shares if share != 0]

    @classmethod
    def filter_categories(
        cls, segments: list[InvoiceTaxSegment], allowed_categories: set[str]
    ) -> list[InvoiceTaxSegment]:
        return [
            segment
            for segment in segments
            if segment.tax_category in allowed_categories
        ]

    @classmethod
    def validate_categories(cls, items) -> None:
        categories = set()
        for item in items:
            category = getattr(item, "effective_tax_category", None)
            if category is None:
                category = getattr(item, "tax_category", "")
            if category:
                categories.add(category)
        if INVOICE_TAX_CATEGORY_OUT_OF_SCOPE in categories and len(categories) > 1:
            raise TapirImproperlyConfigured(
                "An invoice with a position that is not subject to VAT (O) must not contain "
                "any other VAT category (EN 16931 BR-O-11/12)."
            )

    @classmethod
    def get_tax_regime(cls, cache: dict) -> str:
        value = get_parameter_value(key=ParameterKeys.INVOICE_TAX_REGIME, cache=cache)
        if value in (None, ""):
            return INVOICE_TAX_REGIME_STANDARD
        if value not in (
            INVOICE_TAX_REGIME_STANDARD,
            INVOICE_TAX_REGIME_SECTION_24,
            INVOICE_TAX_REGIME_SECTION_19,
        ):
            raise TapirImproperlyConfigured(f"Unknown VAT regime '{value}'.")
        return value

    @classmethod
    def get_tax_note(cls, cache: dict) -> str:
        regime = cls.get_tax_regime(cache=cache)
        if regime == INVOICE_TAX_REGIME_SECTION_24:
            return "Durchschnittssatzbesteuerung nach § 24 UStG"
        if regime == INVOICE_TAX_REGIME_SECTION_19:
            return "Steuerbefreiung für Kleinunternehmer nach § 19 UStG"
        return ""

    @classmethod
    def get_section_19_exemption_reason(cls, cache: dict) -> str:
        reason = get_parameter_value(
            key=ParameterKeys.INVOICE_SECTION_19_EXEMPTION_REASON, cache=cache
        )
        if not reason:
            raise TapirImproperlyConfigured(
                "Category E in the § 19 regime needs an exemption reason."
            )
        return reason

    @classmethod
    def get_association_membership_category(
        cls, member: Member, date: datetime.date, cache: dict
    ) -> str:
        membership = TapirCache.get_member_association_membership_at_date(
            cache=cache, member=member, reference_date=date
        )
        if membership is None:
            return ASSOCIATION_MEMBERSHIP_TAX_CATEGORY_OUT_OF_SCOPE
        return (
            membership.type.tax_category
            or ASSOCIATION_MEMBERSHIP_TAX_CATEGORY_OUT_OF_SCOPE
        )

    @classmethod
    def get_product_category(cls, product_type: ProductType) -> str:
        value = product_type.tax_category
        if value not in (PRODUCT_CATEGORY_TAX_RATE, PRODUCT_CATEGORY_OUT_OF_SCOPE):
            raise TapirImproperlyConfigured(
                f"Unknown product contract tax category '{value}'."
            )
        return value

    @classmethod
    def member_has_taxable_product(cls, member: Member, cache: dict) -> bool:
        return any(
            subscription.product.type.tax_category == PRODUCT_CATEGORY_TAX_RATE
            for subscription in TapirCache.get_all_subscriptions_for_member(
                member_id=member.id, cache=cache
            )
        )

    @classmethod
    def validate_configuration(cls, cache: dict) -> None:
        regime = cls.get_tax_regime(cache=cache)
        cls._validate_zero_category(
            key=ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY, cache=cache
        )
        cls._validate_zero_category(
            key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            cache=cache,
        )
        if (
            get_parameter_value(
                key=ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY, cache=cache
            )
            != ZERO_CATEGORY_OUT_OF_SCOPE
        ):
            raise TapirImproperlyConfigured(
                "Coop shares are out of scope (O); configure O."
            )

        cls._validate_delivery_charge_tax(cache=cache)
        cls._validate_solidarity_contribution_tax(cache=cache)

        if regime == INVOICE_TAX_REGIME_SECTION_19:
            cls.get_section_19_exemption_reason(cache=cache)

    @classmethod
    def _validate_delivery_charge_tax(cls, cache: dict) -> None:
        category = get_parameter_value(
            key=ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY, cache=cache
        )
        if category not in {
            option[0] for option in OPTIONS_DELIVERY_CHARGE_TAX_CATEGORY
        }:
            raise TapirImproperlyConfigured(
                f"Unknown delivery charge tax category '{category}'."
            )
        if category == DELIVERY_CHARGE_TAX_CATEGORY_TAX_RATE:
            cls._validate_tax_rate_parameter(
                key=ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT,
                cache=cache,
            )

    @classmethod
    def _validate_solidarity_contribution_tax(cls, cache: dict) -> None:
        category = get_parameter_value(
            key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            cache=cache,
        )
        if category not in ZERO_CATEGORY_VALUES:
            raise TapirImproperlyConfigured(
                f"Unknown solidarity contribution tax category '{category}'."
            )
        if category == ZERO_CATEGORY_STANDARD:
            cls._validate_tax_rate_parameter(
                key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT,
                cache=cache,
            )

    @classmethod
    def _validate_tax_rate_parameter(cls, key: str, cache: dict) -> Decimal:
        value = get_parameter_value(key=key, cache=cache)
        try:
            return validate_tax_rate_percent(value)
        except ValidationError as error:
            raise TapirImproperlyConfigured(error.message) from error

    @classmethod
    def get_configured_category_code(cls, key: str, cache: dict) -> str:
        value = get_parameter_value(key=key, cache=cache)
        if value == ZERO_CATEGORY_OUT_OF_SCOPE:
            return INVOICE_TAX_CATEGORY_OUT_OF_SCOPE
        if value == ZERO_CATEGORY_EXEMPT:
            return INVOICE_TAX_CATEGORY_EXEMPT
        if value == ZERO_CATEGORY_STANDARD:
            return INVOICE_TAX_CATEGORY_STANDARD
        raise TapirImproperlyConfigured(f"Unknown tax category '{value}' for '{key}'.")

    @classmethod
    def get_allowed_categories_for_purpose(cls, purpose: str, cache: dict) -> set[str]:
        if purpose == INVOICE_PURPOSE_PRODUCT_CONTRACTS:
            return {
                INVOICE_TAX_CATEGORY_STANDARD,
                INVOICE_TAX_CATEGORY_ZERO_RATED,
                INVOICE_TAX_CATEGORY_EXEMPT,
            }
        if purpose == INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE:
            return {INVOICE_TAX_CATEGORY_OUT_OF_SCOPE}
        if purpose == INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP:
            return {INVOICE_TAX_CATEGORY_OUT_OF_SCOPE}
        if purpose == INVOICE_PURPOSE_COOP_SHARES:
            return {INVOICE_TAX_CATEGORY_OUT_OF_SCOPE}
        if purpose == INVOICE_PURPOSE_SOLIDARITY_WITHOUT_PRODUCT:
            code = cls.get_configured_category_code(
                key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
                cache=cache,
            )
            if code == INVOICE_TAX_CATEGORY_STANDARD:
                # A percentage of 0 is zero rated, the § 19 regime turns it into E/0 %.
                return {
                    INVOICE_TAX_CATEGORY_STANDARD,
                    INVOICE_TAX_CATEGORY_ZERO_RATED,
                    INVOICE_TAX_CATEGORY_EXEMPT,
                }
            return {code}
        return {
            INVOICE_TAX_CATEGORY_STANDARD,
            INVOICE_TAX_CATEGORY_ZERO_RATED,
            INVOICE_TAX_CATEGORY_EXEMPT,
            INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
        }

    @classmethod
    def get_tax_range(cls, payment: Payment) -> tuple[datetime.date, datetime.date]:
        range_start = payment.subscription_payment_range_start
        range_end = payment.subscription_payment_range_end
        if range_start is None or range_end is None:
            return payment.due_date, payment.due_date
        return range_start, range_end

    @classmethod
    def _get_product_segments(
        cls,
        member: Member,
        source: str,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> list[InvoiceTaxSegment]:
        regime = cls.get_tax_regime(cache=cache)
        product_type = cls._get_product_type_for_source(
            member=member,
            source=source,
            range_start=range_start,
            range_end=range_end,
            cache=cache,
            ignore_rate_check=regime == INVOICE_TAX_REGIME_SECTION_19,
        )
        weight = cls._get_subscription_weight(
            member=member,
            product_type=product_type,
            range_start=range_start,
            range_end=range_end,
            cache=cache,
        )
        if weight == 0:
            weight = InvoiceItemQuantityService.get_number_of_months(
                range_start, range_end
            )

        if cls.get_product_category(product_type) == PRODUCT_CATEGORY_OUT_OF_SCOPE:
            return [
                cls._out_of_scope_segment(
                    start=range_start,
                    end=range_end,
                    reason=OUT_OF_SCOPE_NO_EXCHANGE_REASON,
                    weight=weight,
                )
            ]
        if regime == INVOICE_TAX_REGIME_SECTION_19:
            return [
                cls._exempt_segment(
                    start=range_start,
                    end=range_end,
                    cache=cache,
                    weight=weight,
                )
            ]

        segments = cls._get_rate_segments_for_product_type(
            product_type=product_type,
            range_start=range_start,
            range_end=range_end,
            cache=cache,
        )
        weighted_segments = []
        for segment in segments:
            segment_weight = cls._get_subscription_weight(
                member=member,
                product_type=product_type,
                range_start=segment.start,
                range_end=segment.end,
                cache=cache,
            )
            if segment_weight == 0:
                segment_weight = InvoiceItemQuantityService.get_number_of_months(
                    segment.start, segment.end
                )
            weighted_segments.append(replace(segment, weight=segment_weight))
        return weighted_segments

    @classmethod
    def _get_solidarity_segments(
        cls,
        member: Member,
        payment: Payment,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> list[InvoiceTaxSegment]:
        without_contract_category = get_parameter_value(
            key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            cache=cache,
        )
        cls._validate_zero_category(
            key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            cache=cache,
        )
        regime = cls.get_tax_regime(cache=cache)
        contributions = [
            contribution
            for contribution in TapirCache.get_all_solidarity_contributions_for_member(
                member_id=member.id, cache=cache
            )
            if contribution.start_date <= range_end
            and contribution.end_date >= range_start
        ]
        configured_product_type = cls._get_configured_solidarity_product_type(
            cache=cache
        )

        if range_end < range_start:
            return []

        boundaries = cls._get_solidarity_boundaries(
            member=member,
            contributions=contributions,
            range_start=range_start,
            range_end=range_end,
            configured_product_type=configured_product_type,
            cache=cache,
        )

        segments: list[InvoiceTaxSegment] = []
        current_key = None
        current_start = None
        current_end = None
        current_weight = Decimal(0)

        for interval_start, next_start in zip(boundaries, boundaries[1:]):
            interval_end = next_start - datetime.timedelta(days=1)
            category, rate, reason, code = cls._get_solidarity_interval_tax(
                member=member,
                payment=payment,
                interval_start=interval_start,
                regime=regime,
                without_contract_category=without_contract_category,
                configured_product_type=configured_product_type,
                cache=cache,
            )
            day_weight = cls._get_solidarity_day_weight(
                contributions=contributions,
                day=interval_start,
            )
            number_of_days = (interval_end - interval_start).days + 1
            key = (category, rate, reason, code)
            if current_key == key:
                current_end = interval_end
                current_weight = cls._add_day_weights(
                    total=current_weight,
                    day_weight=day_weight,
                    number_of_days=number_of_days,
                )
                continue
            if current_key is not None:
                cls._append_segment(
                    segments=segments,
                    key=current_key,
                    start=current_start,
                    end=current_end,
                    weight=current_weight,
                )
            current_key = key
            current_start = interval_start
            current_end = interval_end
            current_weight = cls._add_day_weights(
                total=Decimal(0),
                day_weight=day_weight,
                number_of_days=number_of_days,
            )

        if current_key is not None:
            cls._append_segment(
                segments=segments,
                key=current_key,
                start=current_start,
                end=current_end,
                weight=current_weight,
            )
        return segments

    @classmethod
    def _get_solidarity_interval_tax(
        cls,
        member: Member,
        payment: Payment,
        interval_start: datetime.date,
        regime: str,
        without_contract_category: str,
        configured_product_type: ProductType | None,
        cache: dict,
    ) -> tuple[str, Decimal, str, str]:
        active_subscriptions = cls._get_active_subscriptions(
            member=member, date=interval_start, cache=cache
        )
        if payment.amount < 0 and len(active_subscriptions) == 0:
            raise TapirImproperlyConfigured(
                f"Negative solidarity contribution of member {member.id} has no product "
                f"contract on {interval_start.isoformat()}."
            )
        if active_subscriptions:
            categories = {
                subscription.product.type.tax_category
                for subscription in active_subscriptions
            }
            if categories == {PRODUCT_CATEGORY_OUT_OF_SCOPE}:
                return (
                    INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
                    Decimal(0),
                    OUT_OF_SCOPE_NO_EXCHANGE_REASON,
                    VATEX_EU_O,
                )
            if regime == INVOICE_TAX_REGIME_SECTION_19:
                return (
                    INVOICE_TAX_CATEGORY_EXEMPT,
                    Decimal(0),
                    cls.get_section_19_exemption_reason(cache=cache),
                    "",
                )
            rate = cls._get_solidarity_rate(
                active_subscriptions=active_subscriptions,
                configured_product_type=configured_product_type,
                date=interval_start,
                cache=cache,
            )
            category = (
                INVOICE_TAX_CATEGORY_STANDARD
                if rate > 0
                else INVOICE_TAX_CATEGORY_ZERO_RATED
            )
            return category, rate, "", ""
        return cls._map_zero_category(
            value=without_contract_category,
            cache=cache,
            out_of_scope_reason="Nicht steuerbar (Spende/echter Beitrag)",
            standard_rate_percent=get_parameter_value(
                key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT,
                cache=cache,
            ),
        )

    @staticmethod
    def _append_segment(
        segments: list[InvoiceTaxSegment],
        key: tuple[str, Decimal, str, str],
        start: datetime.date,
        end: datetime.date,
        weight: Decimal,
    ) -> None:
        segments.append(
            InvoiceTaxSegment(
                start=start,
                end=end,
                tax_category=key[0],
                tax_rate=key[1],
                exemption_reason=key[2],
                exemption_reason_code=key[3],
                weight=weight,
            )
        )

    @classmethod
    def _get_solidarity_boundaries(
        cls,
        member: Member,
        contributions,
        range_start: datetime.date,
        range_end: datetime.date,
        configured_product_type: ProductType | None,
        cache: dict,
    ) -> list[datetime.date]:
        boundaries = {range_start, range_end + datetime.timedelta(days=1)}
        subscriptions = [
            subscription
            for subscription in TapirCache.get_all_subscriptions_for_member(
                member_id=member.id, cache=cache
            )
            if subscription.start_date <= range_end
            and (subscription.end_date is None or subscription.end_date >= range_start)
        ]
        cls._add_solidarity_boundaries(
            boundaries=boundaries,
            subscriptions=subscriptions,
            contributions=contributions,
            range_start=range_start,
            range_end=range_end,
        )
        product_types = {subscription.product.type for subscription in subscriptions}
        if configured_product_type is not None:
            product_types.add(configured_product_type)
        cls._add_tax_rate_boundaries(
            boundaries=boundaries,
            product_types=product_types,
            range_start=range_start,
            range_end=range_end,
            cache=cache,
        )
        cls._add_month_boundaries(
            boundaries=boundaries, range_start=range_start, range_end=range_end
        )
        return sorted(boundaries)

    @staticmethod
    def _add_solidarity_boundaries(
        boundaries: set[datetime.date],
        subscriptions,
        contributions,
        range_start: datetime.date,
        range_end: datetime.date,
    ) -> None:
        for subscription in subscriptions:
            boundaries.add(max(subscription.start_date, range_start))
            if subscription.end_date is not None and subscription.end_date < range_end:
                boundaries.add(subscription.end_date + datetime.timedelta(days=1))
        for contribution in contributions:
            boundaries.add(max(contribution.start_date, range_start))
            if contribution.end_date < range_end:
                boundaries.add(contribution.end_date + datetime.timedelta(days=1))

    @staticmethod
    def _add_tax_rate_boundaries(
        boundaries: set[datetime.date],
        product_types,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> None:
        for product_type in product_types:
            for rate in TapirCache.get_product_type_tax_rates(
                product_type=product_type, cache=cache
            ):
                if range_start < rate.valid_from <= range_end:
                    boundaries.add(rate.valid_from)

    @staticmethod
    def _add_month_boundaries(
        boundaries: set[datetime.date],
        range_start: datetime.date,
        range_end: datetime.date,
    ) -> None:
        month_start = get_first_of_next_month(range_start)
        while month_start <= range_end:
            boundaries.add(month_start)
            month_start = get_first_of_next_month(month_start)

    @classmethod
    def _get_solidarity_day_weight(cls, contributions, day: datetime.date) -> Decimal:
        amount = sum(
            (
                contribution.amount
                for contribution in contributions
                if contribution.start_date <= day <= contribution.end_date
            ),
            Decimal(0),
        )
        days_in_month = (get_first_of_next_month(day) - day.replace(day=1)).days
        if amount == 0:
            return Decimal(1) / Decimal(days_in_month)
        return amount / Decimal(days_in_month)

    @classmethod
    def _add_day_weights(
        cls, total: Decimal, day_weight: Decimal, number_of_days: int
    ) -> Decimal:
        # Add the weight once per day instead of multiplying it: Decimal keeps 28 significant
        # digits, and the day-wise sum is the weight the segments have always carried.
        for _ in range(number_of_days):
            total += day_weight
        return total

    @classmethod
    def _get_delivery_charge_segments(
        cls,
        member: Member,
        payment: Payment,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> list[InvoiceTaxSegment]:
        if payment.pickup_location_id is None:
            raise TapirImproperlyConfigured(
                f"Delivery charge payment {payment.id} has no pickup location."
            )
        subscriptions = [
            subscription
            for subscription in TapirCache.get_all_subscriptions_for_member(
                member_id=member.id, cache=cache
            )
            if subscription.start_date <= range_end
            and (subscription.end_date is None or subscription.end_date >= range_start)
        ]
        if len(subscriptions) == 0:
            raise TapirImproperlyConfigured(
                f"Delivery charge payment {payment.id} has no product contract."
            )
        delivery_dates = cls._get_delivery_dates(
            member=member,
            payment=payment,
            subscriptions=subscriptions,
            range_start=range_start,
            range_end=range_end,
            cache=cache,
        )
        if len(delivery_dates) == 0:
            raise TapirImproperlyConfigured(
                f"Delivery charge payment {payment.id} has no delivery dates at its pickup "
                f"location in {range_start} - {range_end}."
            )

        delivery_charge_category = get_parameter_value(
            key=ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY, cache=cache
        )
        if delivery_charge_category != DELIVERY_CHARGE_TAX_CATEGORY_FOLLOW_PRODUCTS:
            return [
                cls._get_fixed_delivery_charge_segment(
                    payment=payment,
                    delivery_dates=delivery_dates,
                    delivery_charge_category=delivery_charge_category,
                    range_start=range_start,
                    range_end=range_end,
                    cache=cache,
                )
            ]
        return cls._get_per_date_delivery_charge_segments(
            member=member,
            payment=payment,
            subscriptions=subscriptions,
            delivery_dates=delivery_dates,
            range_start=range_start,
            range_end=range_end,
            cache=cache,
        )

    @staticmethod
    def _get_delivery_dates(
        member: Member,
        payment: Payment,
        subscriptions,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> set[datetime.date]:
        delivery_dates = (
            MonthPaymentBuilderDeliveryCharges.get_billable_delivery_dates_in_range(
                subscriptions=subscriptions,
                range_start=range_start,
                range_end=range_end,
                cache=cache,
            )
        )
        return {
            date
            for date in delivery_dates
            if MemberPickupLocationGetter.get_member_pickup_location_id_from_cache(
                member_id=member.id, reference_date=date, cache=cache
            )
            == payment.pickup_location_id
        }

    @classmethod
    def _get_fixed_delivery_charge_segment(
        cls,
        payment: Payment,
        delivery_dates: set[datetime.date],
        delivery_charge_category: str,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> InvoiceTaxSegment:
        total_weight = sum(
            (
                PickupLocationDeliveryChargeService.get_delivery_charge_at_date(
                    pickup_location_id=payment.pickup_location_id,
                    reference_date=date,
                    cache=cache,
                )
                for date in delivery_dates
            ),
            Decimal(0),
        )
        if total_weight == 0:
            raise TapirImproperlyConfigured(
                f"Delivery charge payment {payment.id} has no positive delivery charge "
                f"in its period."
            )
        if delivery_charge_category == DELIVERY_CHARGE_TAX_CATEGORY_OUT_OF_SCOPE:
            return cls._out_of_scope_segment(
                start=range_start,
                end=range_end,
                reason=OUT_OF_SCOPE_NO_EXCHANGE_REASON,
                weight=total_weight,
            )
        if delivery_charge_category == DELIVERY_CHARGE_TAX_CATEGORY_TAX_RATE:
            rate = cls._validate_tax_rate_parameter(
                key=ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT,
                cache=cache,
            )
            if cls.get_tax_regime(cache=cache) == INVOICE_TAX_REGIME_SECTION_19:
                return cls._exempt_segment(
                    start=range_start,
                    end=range_end,
                    cache=cache,
                    weight=total_weight,
                )
            return cls._standard_segment(
                start=range_start,
                end=range_end,
                rate=rate,
                weight=total_weight,
            )
        raise TapirImproperlyConfigured(
            f"Unknown delivery charge tax category '{delivery_charge_category}'."
        )

    @classmethod
    def _get_per_date_delivery_charge_segments(
        cls,
        member: Member,
        payment: Payment,
        subscriptions,
        delivery_dates: set[datetime.date],
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> list[InvoiceTaxSegment]:
        product_categories = {
            subscription.product.type.tax_category for subscription in subscriptions
        }
        if product_categories == {PRODUCT_CATEGORY_OUT_OF_SCOPE}:
            return [
                cls._out_of_scope_segment(
                    start=range_start,
                    end=range_end,
                    reason=OUT_OF_SCOPE_NO_EXCHANGE_REASON,
                    weight=Decimal(1),
                )
            ]
        if cls.get_tax_regime(cache=cache) == INVOICE_TAX_REGIME_SECTION_19:
            return [
                cls._exempt_segment(
                    start=range_start,
                    end=range_end,
                    cache=cache,
                    weight=Decimal(1),
                )
            ]

        regime = cls.get_tax_regime(cache=cache)
        segments: list[InvoiceTaxSegment] = []
        current_key = None
        current_start = None
        current_end = None
        current_weight = Decimal(0)
        total_weight = Decimal(0)

        for date in sorted(delivery_dates):
            category, rate, reason, code = cls._get_delivery_charge_interval_tax(
                member=member,
                payment=payment,
                date=date,
                regime=regime,
                cache=cache,
            )
            weight = PickupLocationDeliveryChargeService.get_delivery_charge_at_date(
                pickup_location_id=payment.pickup_location_id,
                reference_date=date,
                cache=cache,
            )
            total_weight += weight
            key = (category, rate, reason, code)
            if current_key == key:
                current_end = date
                current_weight += weight
                continue
            if current_key is not None:
                cls._append_segment(
                    segments=segments,
                    key=current_key,
                    start=current_start,
                    end=current_end,
                    weight=current_weight,
                )
            current_key = key
            current_start = date
            current_end = date
            current_weight = weight
        if total_weight == 0:
            raise TapirImproperlyConfigured(
                f"Delivery charge payment {payment.id} has no positive delivery charge in its "
                f"period."
            )
        if current_key is not None:
            cls._append_segment(
                segments=segments,
                key=current_key,
                start=current_start,
                end=current_end,
                weight=current_weight,
            )
        return segments

    @classmethod
    def _get_delivery_charge_interval_tax(
        cls,
        member: Member,
        payment: Payment,
        date: datetime.date,
        regime: str,
        cache: dict,
    ) -> tuple[str, Decimal, str, str]:
        active_subscriptions = cls._get_active_subscriptions(
            member=member, date=date, cache=cache
        )
        if len(active_subscriptions) == 0:
            raise TapirImproperlyConfigured(
                f"Delivery charge payment {payment.id} has no product contract on "
                f"{date.isoformat()}."
            )
        categories = {
            subscription.product.type.tax_category
            for subscription in active_subscriptions
        }
        if categories == {PRODUCT_CATEGORY_OUT_OF_SCOPE}:
            return (
                INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
                Decimal(0),
                OUT_OF_SCOPE_NO_EXCHANGE_REASON,
                VATEX_EU_O,
            )
        if regime == INVOICE_TAX_REGIME_SECTION_19:
            return (
                INVOICE_TAX_CATEGORY_EXEMPT,
                Decimal(0),
                cls.get_section_19_exemption_reason(cache=cache),
                "",
            )
        rate = cls._get_highest_rate_from_subscriptions(
            subscriptions=active_subscriptions, date=date, cache=cache
        )
        category = (
            INVOICE_TAX_CATEGORY_STANDARD
            if rate > 0
            else INVOICE_TAX_CATEGORY_ZERO_RATED
        )
        return category, rate, "", ""

    @classmethod
    def _get_configured_segment(
        cls,
        key: str,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
        out_of_scope_reason: str,
        weight: Decimal,
        standard_rate_percent: Decimal | None = None,
    ) -> InvoiceTaxSegment:
        return cls._get_value_segment(
            value=get_parameter_value(key=key, cache=cache),
            range_start=range_start,
            range_end=range_end,
            cache=cache,
            out_of_scope_reason=out_of_scope_reason,
            weight=weight,
            standard_rate_percent=standard_rate_percent,
        )

    @classmethod
    def _get_value_segment(
        cls,
        value: str,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
        out_of_scope_reason: str,
        weight: Decimal,
        standard_rate_percent: Decimal | None = None,
    ) -> InvoiceTaxSegment:
        category, rate, reason, code = cls._map_zero_category(
            value=value,
            cache=cache,
            out_of_scope_reason=out_of_scope_reason,
            standard_rate_percent=standard_rate_percent,
        )
        return InvoiceTaxSegment(
            start=range_start,
            end=range_end,
            tax_category=category,
            tax_rate=rate,
            exemption_reason=reason,
            exemption_reason_code=code,
            weight=weight,
        )

    @classmethod
    def _map_zero_category(
        cls,
        value: str,
        cache: dict,
        out_of_scope_reason: str,
        standard_rate_percent: Decimal | None = None,
    ) -> tuple[str, Decimal, str, str]:
        if value == ZERO_CATEGORY_OUT_OF_SCOPE:
            return (
                INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
                Decimal(0),
                out_of_scope_reason,
                VATEX_EU_O,
            )
        if value == ZERO_CATEGORY_EXEMPT:
            reason, code = cls._get_exempt_reason_and_code(cache=cache)
            return INVOICE_TAX_CATEGORY_EXEMPT, Decimal(0), reason, code
        if value == ZERO_CATEGORY_STANDARD:
            if cls.get_tax_regime(cache=cache) == INVOICE_TAX_REGIME_SECTION_19:
                reason, code = cls._get_exempt_reason_and_code(cache=cache)
                return INVOICE_TAX_CATEGORY_EXEMPT, Decimal(0), reason, code
            if standard_rate_percent is None:
                raise TapirImproperlyConfigured(
                    "Category S needs a tax rate percentage."
                )
            rate = validate_tax_rate_percent(standard_rate_percent)
            category = (
                INVOICE_TAX_CATEGORY_STANDARD
                if rate > 0
                else INVOICE_TAX_CATEGORY_ZERO_RATED
            )
            return category, rate, "", ""
        raise TapirImproperlyConfigured(f"Unknown tax category '{value}'.")

    @classmethod
    def _get_exempt_reason_and_code(cls, cache: dict) -> tuple[str, str]:
        if cls.get_tax_regime(cache=cache) == INVOICE_TAX_REGIME_SECTION_19:
            return cls.get_section_19_exemption_reason(cache=cache), ""
        reason = get_parameter_value(
            key=ParameterKeys.INVOICE_TAX_EXEMPTION_REASON, cache=cache
        )
        code = get_parameter_value(
            key=ParameterKeys.INVOICE_TAX_EXEMPTION_REASON_CODE, cache=cache
        )
        if not reason and not code:
            raise TapirImproperlyConfigured(
                "Category E needs an exemption reason (INVOICE_TAX_EXEMPTION_REASON)."
            )
        return reason or "", code or ""

    @classmethod
    def _exempt_segment(
        cls,
        start: datetime.date,
        end: datetime.date,
        cache: dict,
        weight: Decimal,
    ) -> InvoiceTaxSegment:
        reason, code = cls._get_exempt_reason_and_code(cache=cache)
        return InvoiceTaxSegment(
            start=start,
            end=end,
            tax_category=INVOICE_TAX_CATEGORY_EXEMPT,
            tax_rate=Decimal(0),
            exemption_reason=reason,
            exemption_reason_code=code,
            weight=weight,
        )

    @classmethod
    def _validate_zero_category(cls, key: str, cache: dict) -> None:
        value = get_parameter_value(key=key, cache=cache)
        if value not in ZERO_CATEGORY_VALUES:
            raise TapirImproperlyConfigured(
                f"Unknown tax category '{value}' for '{key}'."
            )

    @classmethod
    def _get_product_type_for_source(
        cls,
        member: Member,
        source: str,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
        ignore_rate_check: bool = False,
    ) -> ProductType | None:
        product_types = list(TapirCache.get_all_product_types(cache=cache))
        named_types = [
            product_type
            for product_type in product_types
            if product_type.name == source
        ]
        member_types = {
            subscription.product.type
            for subscription in TapirCache.get_all_subscriptions_for_member(
                member_id=member.id, cache=cache
            )
            if subscription.start_date <= range_end
            and (subscription.end_date is None or subscription.end_date >= range_start)
        }
        candidates = [
            product_type for product_type in named_types if product_type in member_types
        ]
        if len(candidates) == 0:
            candidates = named_types or list(member_types)
        if len(candidates) == 0:
            raise TapirImproperlyConfigured(
                f"No product type found for payment type '{source}'."
            )
        if len(candidates) > 1 and not ignore_rate_check:
            rates = {
                cls._get_rate(product_type=product_type, date=range_start, cache=cache)
                for product_type in candidates
            }
            if len(rates) > 1:
                raise TapirImproperlyConfigured(
                    f"Payment type '{source}' maps to several product types with different "
                    f"tax rates: {sorted(product_type.name for product_type in candidates)}."
                )
        return candidates[0]

    @classmethod
    def _get_rate_segments_for_product_type(
        cls,
        product_type: ProductType,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> list[InvoiceTaxSegment]:
        rates = list(
            TapirCache.get_product_type_tax_rates(
                product_type=product_type, cache=cache
            )
        )
        rate_dates = sorted(
            {
                rate.valid_from
                for rate in rates
                if range_start < rate.valid_from <= range_end
            }
        )
        boundaries = (
            [range_start] + rate_dates + [range_end + datetime.timedelta(days=1)]
        )
        segments: list[InvoiceTaxSegment] = []
        for start, next_start in zip(boundaries, boundaries[1:]):
            end = next_start - datetime.timedelta(days=1)
            rate = cls._get_rate(product_type=product_type, date=start, cache=cache)
            category = (
                INVOICE_TAX_CATEGORY_STANDARD
                if rate > 0
                else INVOICE_TAX_CATEGORY_ZERO_RATED
            )
            if len(segments) > 0 and segments[-1].tax_rate == rate:
                previous = segments[-1]
                segments[-1] = InvoiceTaxSegment(
                    start=previous.start,
                    end=end,
                    tax_category=previous.tax_category,
                    tax_rate=previous.tax_rate,
                    exemption_reason=previous.exemption_reason,
                    exemption_reason_code=previous.exemption_reason_code,
                    weight=previous.weight,
                )
            else:
                segments.append(
                    InvoiceTaxSegment(
                        start=start,
                        end=end,
                        tax_category=category,
                        tax_rate=rate,
                        exemption_reason="",
                        exemption_reason_code="",
                        weight=Decimal(0),
                    )
                )
        return segments

    @classmethod
    def _get_rate(
        cls, product_type: ProductType, date: datetime.date, cache: dict
    ) -> Decimal:
        rates = list(
            TapirCache.get_product_type_tax_rates(
                product_type=product_type, cache=cache
            )
        )
        applicable = [rate for rate in rates if rate.valid_from <= date]
        if len(applicable) == 0:
            raise TapirImproperlyConfigured(
                f"No TaxRate row for product type '{product_type.name}' on {date.isoformat()}."
            )
        rate = max(applicable, key=lambda row: row.valid_from).tax_rate
        fraction = Decimal(str(rate))
        if not fraction.is_finite() or not Decimal(0) <= fraction <= Decimal(1):
            raise TapirImproperlyConfigured(
                f"Der Steuersatz {rate} des Produkttyps '{product_type.name}' ist keine "
                f"gültige Prozentzahl zwischen 0 und 100."
            )
        return (fraction * 100).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    @classmethod
    def _get_highest_active_rate(
        cls, member: Member, date: datetime.date, cache: dict
    ) -> Decimal:
        active_subscriptions = cls._get_active_subscriptions(
            member=member, date=date, cache=cache
        )
        if len(active_subscriptions) == 0:
            return Decimal(0)
        return cls._get_highest_rate_from_subscriptions(
            subscriptions=active_subscriptions, date=date, cache=cache
        )

    @classmethod
    def _get_highest_rate_from_subscriptions(
        cls, subscriptions, date: datetime.date, cache: dict
    ) -> Decimal:
        taxable_subscriptions = [
            subscription
            for subscription in subscriptions
            if subscription.product.type.tax_category == PRODUCT_CATEGORY_TAX_RATE
        ]
        if len(taxable_subscriptions) == 0:
            return Decimal(0)
        return max(
            cls._get_rate(
                product_type=subscription.product.type, date=date, cache=cache
            )
            for subscription in taxable_subscriptions
        )

    @classmethod
    def _get_solidarity_rate(
        cls,
        active_subscriptions,
        configured_product_type: ProductType | None,
        date: datetime.date,
        cache: dict,
    ) -> Decimal:
        active_types = {
            subscription.product.type
            for subscription in active_subscriptions
            if subscription.product.type.tax_category == PRODUCT_CATEGORY_TAX_RATE
        }
        if (
            configured_product_type is not None
            and configured_product_type.tax_category == PRODUCT_CATEGORY_TAX_RATE
            and configured_product_type in active_types
        ):
            return cls._get_rate(
                product_type=configured_product_type, date=date, cache=cache
            )
        if len(active_types) == 0:
            return Decimal(0)
        return max(
            cls._get_rate(product_type=product_type, date=date, cache=cache)
            for product_type in active_types
        )

    @classmethod
    def _get_configured_solidarity_product_type(cls, cache: dict) -> ProductType | None:
        product_type_id = get_parameter_value(
            key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_TAX_PRODUCT_TYPE,
            cache=cache,
        )
        if not product_type_id:
            return None
        for product_type in TapirCache.get_all_product_types(cache=cache):
            if product_type.id == product_type_id:
                return product_type
        raise TapirImproperlyConfigured(
            f"The configured solidarity contribution product type '{product_type_id}' does "
            f"not exist."
        )

    @classmethod
    def _get_active_subscriptions(
        cls, member: Member, date: datetime.date, cache: dict
    ) -> list:
        return [
            subscription
            for subscription in TapirCache.get_all_subscriptions_for_member(
                member_id=member.id, cache=cache
            )
            if subscription.start_date <= date
            and (subscription.end_date is None or date <= subscription.end_date)
        ]

    @classmethod
    def _get_subscription_weight(
        cls,
        member: Member,
        product_type: ProductType,
        range_start: datetime.date,
        range_end: datetime.date,
        cache: dict,
    ) -> Decimal:
        intervals = sorted(
            (
                max(subscription.start_date, range_start),
                (
                    range_end
                    if subscription.end_date is None
                    else min(subscription.end_date, range_end)
                ),
            )
            for subscription in TapirCache.get_all_subscriptions_for_member(
                member_id=member.id, cache=cache
            )
            if subscription.product.type == product_type
            and subscription.start_date <= range_end
            and (subscription.end_date is None or subscription.end_date >= range_start)
        )
        if len(intervals) == 0:
            return Decimal(0)

        merged: list[tuple[datetime.date, datetime.date]] = [intervals[0]]
        for start, end in intervals[1:]:
            previous_start, previous_end = merged[-1]
            if start <= previous_end + datetime.timedelta(days=1):
                merged[-1] = (previous_start, max(previous_end, end))
            else:
                merged.append((start, end))

        total = Decimal(0)
        current = range_start
        while current <= range_end:
            last = min(get_last_day_of_month(current), range_end)
            active_days = sum(
                max(0, (min(end, last) - max(start, current)).days + 1)
                for start, end in merged
            )
            days_in_month = (get_first_of_next_month(current) - current).days
            total += Decimal(active_days) / Decimal(days_in_month)
            current = get_first_of_next_month(current)
        return total

    @classmethod
    def _out_of_scope_segment(
        cls,
        start: datetime.date,
        end: datetime.date,
        reason: str,
        weight: Decimal,
    ) -> InvoiceTaxSegment:
        return InvoiceTaxSegment(
            start=start,
            end=end,
            tax_category=INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
            tax_rate=Decimal(0),
            exemption_reason=reason,
            exemption_reason_code=VATEX_EU_O,
            weight=weight,
        )

    @classmethod
    def _standard_segment(
        cls,
        start: datetime.date,
        end: datetime.date,
        rate: Decimal,
        weight: Decimal,
    ) -> InvoiceTaxSegment:
        return InvoiceTaxSegment(
            start=start,
            end=end,
            tax_category=(
                INVOICE_TAX_CATEGORY_STANDARD
                if rate > 0
                else INVOICE_TAX_CATEGORY_ZERO_RATED
            ),
            tax_rate=rate,
            exemption_reason="",
            exemption_reason_code="",
            weight=weight,
        )
