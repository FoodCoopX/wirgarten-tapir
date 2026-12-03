import datetime
from decimal import Decimal
from typing import Set


from tapir.associations.models import (
    AssociationMembershipTypePrice,
    AssociationMembership,
)
from tapir.bakery.models import (
    AvailableBreadsForDeliveryDay,
    Bread,
    BreadDelivery,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.models import MailingListTemplate
from tapir.deliveries.models import (
    Joker,
    DeliveryDayAdjustment,
    DeliveryDonation,
    CustomCycleScheduledDeliveryWeek,
)
from tapir.payments.models import (
    MemberPaymentRhythm,
    MemberCredit,
    PaymentExportExclusionPeriod,
)
from tapir.pickup_locations.models import PickupLocationDeliveryCharge
from tapir.pickup_locations.models import ProductBasketSizeEquivalence
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.subscriptions.models import NoticePeriod
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    UnconfirmedChangesProvider,
)
from tapir.utils.services.tapir_cache_manager import TapirCacheManager
from tapir.utils.shortcuts import get_from_cache_or_compute, get_monday
from tapir.wirgarten.models import (
    Subscription,
    ProductType,
    Product,
    ProductPrice,
    PickupLocation,
    PickupLocationOpeningTime,
    LocationRoute,
    CoopShareTransaction,
    ProductCapacity,
    GrowingPeriod,
    Member,
    TaxRate,
    MandateReference,
    Payment,
    MemberExtraEmail,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_today


class TapirCache:
    @classmethod
    def get_all_subscriptions(cls, cache: dict) -> Set[Subscription]:
        key = "all_subscriptions"
        TapirCacheManager.register_key_in_category(
            cache=cache, key=key, category=TapirCacheManager.CATEGORY_SUBSCRIPTIONS
        )
        return get_from_cache_or_compute(
            cache,
            key,
            lambda: set(
                Subscription.objects.select_related(
                    "member", "product", "product__type", "mandate_ref"
                )
            ),
        )

    @classmethod
    def get_all_solidarity_contributions(
        cls, cache: dict
    ) -> Set[SolidarityContribution]:
        return get_from_cache_or_compute(
            cache,
            "all_solidarity_contributions",
            lambda: set(SolidarityContribution.objects.select_related("member")),
        )

    @classmethod
    def get_all_subscriptions_for_member(
        cls, member_id: str, cache: dict
    ) -> list[Subscription]:
        key = "all_subscriptions_by_member_id"
        TapirCacheManager.register_key_in_category(
            cache=cache, key=key, category=TapirCacheManager.CATEGORY_SUBSCRIPTIONS
        )

        def compute():
            result = {}
            for subscription in cls.get_all_subscriptions(cache=cache):
                result.setdefault(subscription.member_id, []).append(subscription)
            return result

        subscriptions_by_member_id = get_from_cache_or_compute(cache, key, compute)
        return subscriptions_by_member_id.get(member_id, [])

    @classmethod
    def get_all_solidarity_contributions_for_member(
        cls, member_id: str, cache: dict
    ) -> list[SolidarityContribution]:
        def compute():
            result = {}
            for contribution in cls.get_all_solidarity_contributions(cache=cache):
                result.setdefault(contribution.member_id, []).append(contribution)
            return result

        contributions_by_member_id = get_from_cache_or_compute(
            cache, "all_solidarity_contributions_by_member_id", compute
        )
        return contributions_by_member_id.get(member_id, [])

    @classmethod
    def get_confirmed_member_extra_emails_for_member(
        cls, member_id: str, cache: dict
    ) -> list[MemberExtraEmail]:
        def compute():
            result = {}
            for extra_email in MemberExtraEmail.objects.filter(
                confirmed_on__isnull=False
            ).order_by("email"):
                result.setdefault(extra_email.member_id, []).append(extra_email)
            return result

        extra_emails_by_member_id = get_from_cache_or_compute(
            cache, "confirmed_member_extra_emails_by_member_id", compute
        )
        return extra_emails_by_member_id.get(member_id, [])

    @classmethod
    def get_confirmed_member_extra_email_with_address(
        cls, address: str, cache: dict
    ) -> MemberExtraEmail | None:
        extra_email_by_address = get_from_cache_or_compute(
            cache,
            "confirmed_member_extra_email_by_address",
            lambda: {
                extra_email.email: extra_email
                for extra_email in MemberExtraEmail.objects.filter(
                    confirmed_on__isnull=False
                )
            },
        )
        return extra_email_by_address.get(address)

    @classmethod
    def get_all_mailing_list_templates(cls, cache: dict) -> list[MailingListTemplate]:
        return get_from_cache_or_compute(
            cache,
            "all_mailing_list_templates",
            lambda: list(MailingListTemplate.objects.all()),
        )

    @classmethod
    def get_mailing_list_template(
        cls, template_name: MailmanTemplateName, list_id: str | None, cache: dict
    ) -> MailingListTemplate | None:
        templates_by_name_and_list_id = get_from_cache_or_compute(
            cache,
            "mailing_list_templates_by_name_and_list_id",
            lambda: {
                (template.template_name, template.list_id): template
                for template in cls.get_all_mailing_list_templates(cache=cache)
            },
        )
        return templates_by_name_and_list_id.get((template_name, list_id))

    @classmethod
    def is_member_main_address(cls, address: str, cache: dict) -> bool:
        return (
            cls.get_member_id_with_main_address(address=address, cache=cache)
            is not None
        )

    @classmethod
    def get_member_id_with_main_address(cls, address: str, cache: dict) -> str | None:
        member_ids_by_main_address = get_from_cache_or_compute(
            cache,
            "member_ids_by_main_address",
            lambda: dict(Member.objects.values_list("email", "id")),
        )
        return member_ids_by_main_address.get(address)

    @classmethod
    def get_subscriptions_active_at_date(
        cls, reference_date: datetime.date, cache: dict
    ):
        key = "subscriptions_by_date"
        TapirCacheManager.register_key_in_category(
            cache=cache, key=key, category=TapirCacheManager.CATEGORY_SUBSCRIPTIONS
        )

        def compute():
            all_subscriptions = cls.get_all_subscriptions(cache)
            return {
                subscription
                for subscription in all_subscriptions
                if subscription.start_date <= reference_date
                and (
                    subscription.end_date is None
                    or reference_date <= subscription.end_date
                )
            }

        subscriptions_by_date = get_from_cache_or_compute(cache, key, lambda: {})
        return get_from_cache_or_compute(subscriptions_by_date, reference_date, compute)

    @classmethod
    def get_solidarity_contributions_active_at_date(
        cls, reference_date: datetime.date, cache: dict
    ) -> set[SolidarityContribution]:
        def compute():
            all_contributions = cls.get_all_solidarity_contributions(cache)
            return {
                contribution
                for contribution in all_contributions
                if contribution.start_date <= reference_date <= contribution.end_date
            }

        contributions_by_date = get_from_cache_or_compute(
            cache, "solidarity_contributions_by_date", lambda: {}
        )
        return get_from_cache_or_compute(contributions_by_date, reference_date, compute)

    @classmethod
    def get_active_and_future_subscriptions_by_member_id(
        cls, cache: dict, reference_date: datetime.date
    ):
        key = "subscriptions_by_date_and_member_id"
        TapirCacheManager.register_key_in_category(
            cache=cache, key=key, category=TapirCacheManager.CATEGORY_SUBSCRIPTIONS
        )

        def compute():
            active_and_future_subscriptions = sorted(
                (
                    subscription
                    for subscription in cls.get_all_subscriptions(cache)
                    if subscription.end_date >= reference_date
                ),
                key=lambda subscription: (
                    subscription.product.type.order_in_bestellwizard,
                    subscription.product.name,
                ),
            )

            subscriptions_by_member_id: dict[str, list[Subscription]] = {}
            for subscription in active_and_future_subscriptions:
                if subscription.member_id not in subscriptions_by_member_id:
                    subscriptions_by_member_id[subscription.member_id] = []
                subscriptions_by_member_id[subscription.member_id].append(subscription)
            return subscriptions_by_member_id

        subscriptions_by_date_and_member_id = get_from_cache_or_compute(
            cache, key, lambda: {}
        )
        return get_from_cache_or_compute(
            subscriptions_by_date_and_member_id, reference_date, compute
        )

    @classmethod
    def get_subscriptions_by_delivery_cycle(
        cls, cache: dict, delivery_cycle
    ) -> Set[Subscription]:
        key = "subscriptions_by_delivery_cycle"
        TapirCacheManager.register_key_in_category(
            cache=cache, key=key, category=TapirCacheManager.CATEGORY_SUBSCRIPTIONS
        )

        subscriptions_by_delivery_cycle = get_from_cache_or_compute(
            cache, key, lambda: {}
        )
        return get_from_cache_or_compute(
            subscriptions_by_delivery_cycle,
            delivery_cycle,
            lambda: set(
                Subscription.objects.filter(
                    product__type__delivery_cycle=delivery_cycle
                ).order_by("id")
            ),
        )

    @classmethod
    def get_subscriptions_affected_by_jokers(cls, cache: dict):
        key = "subscriptions_affected_by_jokers"
        TapirCacheManager.register_key_in_category(
            cache=cache, key=key, category=TapirCacheManager.CATEGORY_SUBSCRIPTIONS
        )

        return get_from_cache_or_compute(
            cache,
            key,
            lambda: Subscription.objects.filter(
                product__type__is_affected_by_jokers=True
            ),
        )

    @classmethod
    def get_product_type_by_id(cls, cache: dict, product_type_id: str):
        product_types_by_id = get_from_cache_or_compute(
            cache, "product_types_by_id", lambda: {}
        )
        return get_from_cache_or_compute(
            product_types_by_id,
            product_type_id,
            lambda: ProductType.objects.get(id=product_type_id),
        )

    @classmethod
    def get_products_with_product_type(cls, cache: dict, product_type_id: str):
        product_by_product_type_id = get_from_cache_or_compute(
            cache, "product_by_product_type_id", lambda: {}
        )

        return get_from_cache_or_compute(
            product_by_product_type_id,
            product_type_id,
            lambda: set(Product.objects.filter(type_id=product_type_id)),
        )

    @classmethod
    def get_delivery_charges_by_pickup_location_id(
        cls, cache: dict, pickup_location_id: str
    ) -> list[PickupLocationDeliveryCharge]:
        delivery_charges_by_pickup_location_id = get_from_cache_or_compute(
            cache, "delivery_charges_by_pickup_location_id", lambda: {}
        )

        def compute():
            return list(
                PickupLocationDeliveryCharge.objects.filter(
                    pickup_location_id=pickup_location_id
                ).order_by("valid_from")
            )

        return get_from_cache_or_compute(
            delivery_charges_by_pickup_location_id,
            pickup_location_id,
            compute,
        )

    @classmethod
    def get_product_prices_by_product_id(cls, cache: dict, product_id: str):
        product_prices_by_product_id = get_from_cache_or_compute(
            cache, "product_prices_by_product_id", lambda: {}
        )

        def compute():
            return set(
                ProductPrice.objects.filter(product_id=product_id).order_by(
                    "valid_from"
                )
            )

        return get_from_cache_or_compute(
            product_prices_by_product_id,
            product_id,
            compute,
        )

    @classmethod
    def get_all_products(cls, cache: dict):
        return get_from_cache_or_compute(
            cache,
            "all_products",
            lambda: set(Product.objects.order_by("id").select_related("type")),
        )

    @classmethod
    def get_all_product_types(cls, cache: dict):
        return get_from_cache_or_compute(
            cache, "all_product_types", lambda: set(ProductType.objects.order_by("id"))
        )

    @classmethod
    def get_subscriptions_by_product_type(cls, cache: dict):
        key = "subscriptions_by_product_type"
        TapirCacheManager.register_key_in_category(
            cache=cache, key=key, category=TapirCacheManager.CATEGORY_SUBSCRIPTIONS
        )

        def compute():
            subscriptions_by_product_type = {
                product_type: set()
                for product_type in ProductType.objects.order_by(
                    "order_in_bestellwizard"
                )
            }
            subscriptions = Subscription.objects.select_related("product__type")
            for subscription in subscriptions:
                subscriptions_by_product_type[subscription.product.type].add(
                    subscription
                )
            return subscriptions_by_product_type

        return get_from_cache_or_compute(cache, key, compute)

    @classmethod
    def get_product_by_name_iexact(cls, cache: dict, product_name: str):
        products = cls.get_all_products(cache)

        products_by_name_iexact = get_from_cache_or_compute(
            cache, "products_by_name_iexact", lambda: {}
        )

        def name_matches(product: Product):
            return product.name.casefold() == product_name.casefold()

        return get_from_cache_or_compute(
            products_by_name_iexact,
            product_name,
            lambda: next(filter(name_matches, products), None),
        )

    @classmethod
    def get_last_subscription(cls, cache: dict):
        key = "last_subscription"
        TapirCacheManager.register_key_in_category(
            cache=cache, key=key, category=TapirCacheManager.CATEGORY_SUBSCRIPTIONS
        )

        return get_from_cache_or_compute(
            cache,
            key,
            lambda: Subscription.objects.filter(end_date__isnull=False)
            .order_by("end_date")
            .last(),
        )

    @classmethod
    def get_product_types_in_standard_order(cls, cache: dict):
        return get_from_cache_or_compute(
            cache,
            "product_types_in_standard_order",
            lambda: ProductType.objects.order_by("order_in_bestellwizard"),
        )

    @classmethod
    def get_pickup_location_by_id(
        cls, cache: dict, pickup_location_id: str | None
    ) -> PickupLocation | None:
        if pickup_location_id is None:
            return None

        return cls._get_pickup_locations_by_id(cache=cache).get(
            pickup_location_id, None
        )

    @classmethod
    def get_all_pickup_locations(cls, cache: dict) -> list[PickupLocation]:
        return list(cls._get_pickup_locations_by_id(cache=cache).values())

    @classmethod
    def _get_pickup_locations_by_id(cls, cache: dict) -> dict[str, PickupLocation]:
        return get_from_cache_or_compute(
            cache,
            "pickup_location_by_id",
            lambda: {
                pickup_location.id: pickup_location
                for pickup_location in PickupLocation.objects.all()
            },
        )

    @classmethod
    def get_location_route_by_id(
        cls, cache: dict, location_route_id: str
    ) -> LocationRoute | None:
        return get_from_cache_or_compute(
            cache,
            "location_route_by_id",
            lambda: {
                location_route.id: location_route
                for location_route in LocationRoute.objects.all()
            },
        ).get(location_route_id, None)

    @classmethod
    def get_product_by_id(cls, cache: dict, product_id):
        if product_id is None:
            return None

        def compute():
            return {
                product.id: product
                for product in Product.objects.select_related("type")
            }

        product_by_id_cache = get_from_cache_or_compute(
            cache, "product_by_id", lambda: compute()
        )
        return product_by_id_cache.get(product_id, None)

    @classmethod
    def get_opening_times_by_pickup_location_id(cls, cache: dict, pickup_location_id):
        opening_times_by_pickup_location_id_cache = get_from_cache_or_compute(
            cache, "opening_times_by_pickup_location_id", lambda: {}
        )

        def compute():
            delivery_day = get_parameter_value(
                key=ParameterKeys.DELIVERY_DAY, cache=cache
            )
            opening_times = PickupLocationOpeningTime.objects.filter(
                pickup_location_id=pickup_location_id
            )
            return sorted(
                opening_times,
                key=lambda opening_time: (
                    0 if opening_time.day_of_week >= delivery_day else 1,
                    opening_time.day_of_week,
                ),
            )

        return get_from_cache_or_compute(
            cache=opening_times_by_pickup_location_id_cache,
            key=pickup_location_id,
            compute_function=compute,
        )

    @classmethod
    def get_delivery_day_by_pickup_location_id(cls, cache: dict) -> dict:
        def compute():
            delivery_days = {}
            for (
                pickup_location_id,
                day_of_week,
            ) in PickupLocationOpeningTime.objects.values_list(
                "pickup_location_id", "day_of_week"
            ):
                current = delivery_days.get(pickup_location_id)
                if current is None or day_of_week < current:
                    delivery_days[pickup_location_id] = day_of_week
            return delivery_days

        return get_from_cache_or_compute(
            cache, "delivery_day_by_pickup_location_id", compute
        )

    @classmethod
    def get_unconfirmed_coop_share_purchases_by_member_id(cls, cache: dict):
        def compute():
            transactions = cls.get_unconfirmed_coop_share_purchases(cache=cache)
            transactions_by_member_id = {}
            for transaction in transactions:
                if transaction.member_id not in transactions_by_member_id:
                    transactions_by_member_id[transaction.member_id] = []
                transactions_by_member_id[transaction.member_id].append(transaction)
            return transactions_by_member_id

        return get_from_cache_or_compute(
            cache, "unconfirmed_coop_share_transactions_by_member_id", compute
        )

    @classmethod
    def get_unconfirmed_coop_share_purchases(cls, cache: dict):
        return get_from_cache_or_compute(
            cache,
            "unconfirmed_coop_share_purchases",
            lambda: list(UnconfirmedChangesProvider.get_unconfirmed_share_purchases()),
        )

    @classmethod
    def get_unconfirmed_solidarity_contributions_by_member_id(
        cls, cache: dict
    ) -> dict[str, list[SolidarityContribution]]:
        def compute():
            contributions_by_member_id = {}
            for (
                contribution
            ) in UnconfirmedChangesProvider.get_unconfirmed_solidarity_contributions():
                if contribution.member_id not in contributions_by_member_id:
                    contributions_by_member_id[contribution.member_id] = []
                contributions_by_member_id[contribution.member_id].append(contribution)
            return contributions_by_member_id

        return get_from_cache_or_compute(
            cache, "unconfirmed_solidarity_contributions_by_member_id", compute
        )

    @classmethod
    def get_product_type_capacity_at_date(
        cls, cache: dict, product_type: ProductType, reference_date: datetime.date
    ):
        return cls.get_product_type_capacity_at_date_by_id(
            cache=cache, product_type_id=product_type.id, reference_date=reference_date
        )

    @classmethod
    def get_product_type_capacity_at_date_by_id(
        cls, cache: dict, product_type_id: str, reference_date: datetime.date
    ):
        def compute_full():
            result = {}
            for product_capacity in ProductCapacity.objects.all().select_related(
                "period", "product_type"
            ):
                result.setdefault(product_capacity.period_id, {})[
                    product_capacity.product_type_id
                ] = product_capacity
            return result

        product_type_capacities_by_growing_period_id = get_from_cache_or_compute(
            cache, "product_type_capacities_by_growing_period_id", compute_full
        )

        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=reference_date, cache=cache
        )
        if growing_period is None:
            return None

        return product_type_capacities_by_growing_period_id.get(
            growing_period.id, {}
        ).get(product_type_id, None)

    @classmethod
    def get_all_growing_periods_ascending(cls, cache: dict):
        return get_from_cache_or_compute(
            cache,
            "all_growing_periods",
            lambda: list(GrowingPeriod.objects.order_by("start_date")),
        )

    @classmethod
    def get_first_growing_period_starting_after(
        cls, reference_date: datetime.date, cache: dict
    ) -> GrowingPeriod | None:
        return next(
            (
                growing_period
                for growing_period in cls.get_all_growing_periods_ascending(cache=cache)
                if growing_period.start_date > reference_date
            ),
            None,
        )

    @classmethod
    def get_growing_period_at_date(
        cls, reference_date: datetime.date, cache: dict
    ) -> GrowingPeriod | None:
        if reference_date is None:
            reference_date = get_today(cache=cache)

        def compute():
            growing_periods = cls.get_all_growing_periods_ascending(cache=cache)
            for growing_period in growing_periods:
                if (
                    growing_period.start_date
                    <= reference_date
                    <= growing_period.end_date
                ):
                    return growing_period
            return None

        growing_periods_by_date_cache = get_from_cache_or_compute(
            cache, "growing_periods_by_date", lambda: {}
        )
        return get_from_cache_or_compute(
            growing_periods_by_date_cache, reference_date, compute
        )

    @classmethod
    def get_growing_period_owning_week(
        cls, reference_date: datetime.date, cache: dict
    ) -> GrowingPeriod | None:
        # Like ISO years, a growing period owns the weeks whose Thursday it contains
        thursday = get_monday(reference_date) + datetime.timedelta(days=3)
        return cls.get_growing_period_at_date(reference_date=thursday, cache=cache)

    @classmethod
    def get_payment_rhythms_objects_by_member(
        cls, cache: dict
    ) -> dict[Member, list[MemberPaymentRhythm]]:
        key = "payment_rhythms_by_member"
        TapirCacheManager.register_key_in_category(
            cache=cache, key=key, category=TapirCacheManager.CATEGORY_PAYMENT_RHYTHMS
        )

        def compute():
            result = {}
            all_rhythms = MemberPaymentRhythm.objects.select_related("member").order_by(
                "valid_from"
            )
            for rhythm in all_rhythms:
                if rhythm.member not in result:
                    result[rhythm.member] = []
                result[rhythm.member].append(rhythm)
            return result

        return get_from_cache_or_compute(cache, key, compute)

    @classmethod
    def get_member_payment_rhythm_object(
        cls, member: Member, reference_date: datetime.date, cache: dict
    ):
        payment_rhythms_by_member = cls.get_payment_rhythms_objects_by_member(
            cache=cache
        )
        member_payment_rhythms = payment_rhythms_by_member.get(member, [])

        rhythm_at_date = None
        for rhythm in member_payment_rhythms:
            # member_payment_rhythms is assumed sorted by valid_from ascending
            if rhythm.valid_from <= reference_date:
                rhythm_at_date = rhythm

        return rhythm_at_date

    @classmethod
    def get_payments_by_mandate_ref_and_type(
        cls, cache: dict, payment_type: str, mandate_ref: MandateReference
    ) -> set[Payment]:
        def compute():
            payments = Payment.objects.select_related("mandate_ref")
            result = {}
            for payment in payments:
                if payment.mandate_ref not in result:
                    result[payment.mandate_ref] = {}
                if payment.type not in result[payment.mandate_ref]:
                    result[payment.mandate_ref][payment.type] = set()
                result[payment.mandate_ref][payment.type].add(payment)
            return result

        payments_by_mandate_ref_and_product_type = get_from_cache_or_compute(
            cache=cache,
            key="payments_by_mandate_ref_and_type",
            compute_function=compute,
        )

        return payments_by_mandate_ref_and_product_type.get(mandate_ref, {}).get(
            payment_type, set()
        )

    @classmethod
    def get_product_type_tax_rates(cls, product_type: ProductType, cache: dict):
        tax_rates_by_product_type = get_from_cache_or_compute(
            cache=cache, key="tax_rates_by_product_type", compute_function=lambda: {}
        )

        def compute():
            return TaxRate.objects.filter(product_type=product_type)

        return get_from_cache_or_compute(
            cache=tax_rates_by_product_type, key=product_type, compute_function=compute
        )

    @classmethod
    def get_notice_period_object(
        cls,
        product_type: ProductType,
        growing_period: GrowingPeriod,
        cache: dict,
    ):
        notice_period_by_product_type = get_from_cache_or_compute(
            cache=cache,
            key="notice_period_by_product_type",
            compute_function=lambda: {},
        )
        notice_period_by_growing_period = get_from_cache_or_compute(
            cache=notice_period_by_product_type,
            key=product_type,
            compute_function=lambda: {},
        )

        return get_from_cache_or_compute(
            cache=notice_period_by_growing_period,
            key=growing_period,
            compute_function=lambda: NoticePeriod.objects.filter(
                product_type=product_type,
                growing_period=growing_period,
            ).first(),
        )

    @classmethod
    def get_member_solidarity_contribution_at_date(
        cls, member_id: str, reference_date: datetime.date, cache: dict
    ) -> Decimal:
        solidarity_contributions_by_member_id = get_from_cache_or_compute(
            cache=cache,
            key="solidarity_contributions_by_member_id",
            compute_function=lambda: {},
        )

        contributions_for_this_member = get_from_cache_or_compute(
            cache=solidarity_contributions_by_member_id,
            key=member_id,
            compute_function=lambda: {},
        )

        def compute() -> Decimal:
            contributions = cls.get_all_solidarity_contributions_for_member(
                member_id=member_id, cache=cache
            )
            return sum(
                (
                    contribution.amount
                    for contribution in contributions
                    if contribution.start_date
                    <= reference_date
                    <= contribution.end_date
                ),
                start=Decimal(0),
            )

        return get_from_cache_or_compute(
            cache=contributions_for_this_member,
            key=reference_date,
            compute_function=compute,
        )

    @classmethod
    def get_base_product_by_product_type_id(cls, product_type_id: str, cache: dict):
        base_product_by_product_type_id = get_from_cache_or_compute(
            cache=cache,
            key="base_product_by_product_type_id",
            compute_function=lambda: {},
        )

        return get_from_cache_or_compute(
            base_product_by_product_type_id,
            key=product_type_id,
            compute_function=lambda: Product.objects.filter(
                type_id=product_type_id, base=True
            ).first(),
        )

    @classmethod
    def get_number_of_jokers_used_by_member_in_growing_period(
        cls, member_id: str, growing_period: GrowingPeriod, cache: dict
    ):
        uses_by_member_id = get_from_cache_or_compute(
            cache=cache,
            key="number_of_jokers_used_by_member_in_growing_period",
            compute_function=lambda: {},
        )
        uses_by_growing_period_id = get_from_cache_or_compute(
            cache=uses_by_member_id, key=member_id, compute_function=lambda: {}
        )

        def compute():
            return Joker.objects.filter(
                member_id=member_id,
                date__gte=growing_period.start_date,
                date__lte=growing_period.end_date,
            ).count()

        return get_from_cache_or_compute(
            cache=uses_by_growing_period_id,
            key=growing_period.id,
            compute_function=compute,
        )

    @classmethod
    def get_all_jokers_for_member(cls, member_id: str, cache: dict):
        def compute():
            result = {}
            for joker in Joker.objects.order_by("date"):
                result.setdefault(joker.member_id, []).append(joker)
            return result

        jokers_by_member_id = get_from_cache_or_compute(
            cache=cache, key="jokers_by_member_id", compute_function=compute
        )
        return jokers_by_member_id.get(member_id, [])

    @classmethod
    def get_delivery_day_adjustment(
        cls, growing_period_id: str, calendar_week: int, cache: dict
    ):
        delivery_adjustment_by_growing_period_id = get_from_cache_or_compute(
            cache, "delivery_adjustments_by_growing_period_id", lambda: {}
        )

        def compute():
            adjustments = DeliveryDayAdjustment.objects.filter(
                growing_period_id=growing_period_id
            )
            return {adjustment.calendar_week: adjustment for adjustment in adjustments}

        delivery_adjustments_by_calendar_week = get_from_cache_or_compute(
            cache=delivery_adjustment_by_growing_period_id,
            key=growing_period_id,
            compute_function=compute,
        )

        return delivery_adjustments_by_calendar_week.get(calendar_week, None)

    @classmethod
    def get_all_delivery_donations_for_member(cls, member_id: str, cache: dict):
        donations_by_member_id = get_from_cache_or_compute(
            cache=cache, key="donations_by_member_id", compute_function=lambda: {}
        )

        def compute():
            return list(
                DeliveryDonation.objects.filter(member_id=member_id).order_by("date")
            )

        return get_from_cache_or_compute(
            cache=donations_by_member_id, key=member_id, compute_function=compute
        )

    @classmethod
    def get_delivered_weeks_for_custom_cycle(
        cls, product_type: ProductType, growing_period: GrowingPeriod, cache: dict
    ):
        delivery_weeks_by_product_type_and_growing_period = get_from_cache_or_compute(
            cache=cache,
            key="delivery_weeks_by_product_type_and_growing_period",
            compute_function=lambda: {},
        )
        delivery_weeks_by_growing_period = get_from_cache_or_compute(
            cache=delivery_weeks_by_product_type_and_growing_period,
            key=product_type,
            compute_function=lambda: {},
        )

        def compute():
            return set(
                CustomCycleScheduledDeliveryWeek.objects.filter(
                    product_type=product_type, growing_period=growing_period
                ).values_list("calendar_week", flat=True)
            )

        return get_from_cache_or_compute(
            cache=delivery_weeks_by_growing_period,
            key=growing_period,
            compute_function=compute,
        )

    @classmethod
    def get_all_scheduled_weeks_for_custom_cycle(
        cls, product_type: ProductType, cache: dict
    ):
        scheduled_weeks_by_product_type = get_from_cache_or_compute(
            cache=cache,
            key="scheduled_weeks_by_product_type",
            compute_function=lambda: {},
        )

        return get_from_cache_or_compute(
            cache=scheduled_weeks_by_product_type,
            key=product_type,
            compute_function=lambda: CustomCycleScheduledDeliveryWeek.objects.filter(
                product_type=product_type
            ),
        )

    @classmethod
    def get_member_credits(cls, cache: dict, member_id: str):
        def compute():
            credits_by_member: dict[str, list[MemberCredit]] = {}
            for credit in MemberCredit.objects.order_by("due_date"):
                credits_by_member.setdefault(str(credit.member_id), []).append(credit)
            return credits_by_member

        credits_by_member_cache = get_from_cache_or_compute(
            cache=cache, key="credits_by_member", compute_function=compute
        )

        return credits_by_member_cache.get(member_id, [])

    @classmethod
    def get_payment_export_exclusion_periods_for_member(
        cls, member_id: str, cache: dict
    ) -> list[PaymentExportExclusionPeriod]:
        def compute():
            periods_by_member_id: dict[str, list[PaymentExportExclusionPeriod]] = {}
            for period in PaymentExportExclusionPeriod.objects.order_by("start_date"):
                periods_by_member_id.setdefault(period.member_id, []).append(period)
            return periods_by_member_id

        return get_from_cache_or_compute(
            cache=cache,
            key="payment_export_exclusion_periods_by_member_id",
            compute_function=compute,
        ).get(member_id, [])

    @classmethod
    def get_association_membership_type_prices(
        cls, type_id: str, cache: dict
    ) -> list[AssociationMembershipTypePrice]:
        def compute():
            prices_by_type: dict[str, list[AssociationMembershipTypePrice]] = {}
            for price in AssociationMembershipTypePrice.objects.order_by("valid_from"):
                prices_by_type.setdefault(str(price.type_id), []).append(price)
            return prices_by_type

        prices_by_type_cache = get_from_cache_or_compute(
            cache=cache,
            key="association_membership_type_prices_by_type",
            compute_function=compute,
        )

        return prices_by_type_cache.get(type_id, [])

    @classmethod
    def get_association_membership_price_object_at_date(
        cls, type_id: str, reference_date: datetime.date, cache: dict
    ):
        membership_type_prices_by_type_and_date_cache = get_from_cache_or_compute(
            cache=cache,
            key="membership_type_prices_by_type_and_date",
            compute_function=lambda: {},
        )
        membership_type_prices_by_date_cache = get_from_cache_or_compute(
            cache=membership_type_prices_by_type_and_date_cache,
            key=type_id,
            compute_function=lambda: {},
        )

        def compute():
            prices_for_this_type = cls.get_association_membership_type_prices(
                type_id=type_id, cache=cache
            )
            for price in reversed(prices_for_this_type):
                if price.valid_from <= reference_date:
                    return price
            return None

        return get_from_cache_or_compute(
            cache=membership_type_prices_by_date_cache,
            key=reference_date,
            compute_function=compute,
        )

    @classmethod
    def get_all_association_memberships(cls, cache: dict) -> Set[AssociationMembership]:
        return get_from_cache_or_compute(
            cache,
            "all_association_memberships",
            lambda: set(AssociationMembership.objects.select_related("member", "type")),
        )

    @classmethod
    def get_member_association_memberships(cls, cache: dict, member: Member):
        cache_by_member_id: dict[str, list[AssociationMembership]] = (
            get_from_cache_or_compute(
                cache=cache,
                key="association_memberships_by_member_id",
                compute_function=lambda: {},
            )
        )

        def compute():
            for membership in cls.get_all_association_memberships(cache=cache):
                cache_by_member_id.setdefault(membership.member.id, []).append(
                    membership
                )
            return cache_by_member_id.get(member.id, [])

        return get_from_cache_or_compute(
            cache=cache_by_member_id, key=member.id, compute_function=compute
        )

    @classmethod
    def get_member_association_membership_at_date(
        cls, cache: dict, member: Member, reference_date: datetime.date
    ):
        cache_by_member_id: dict[
            str, dict[datetime.date, AssociationMembership | None]
        ] = get_from_cache_or_compute(
            cache=cache,
            key="association_memberships_by_member_id_and_date",
            compute_function=lambda: {},
        )
        cache_by_date: dict[datetime.date, AssociationMembership | None] = (
            get_from_cache_or_compute(
                cache=cache_by_member_id, key=member.id, compute_function=lambda: {}
            )
        )

        def compute():
            for membership in cls.get_member_association_memberships(
                cache=cache, member=member
            ):
                if membership.start_date <= reference_date and (
                    membership.end_date is None or membership.end_date >= reference_date
                ):
                    return membership
            return None

        return get_from_cache_or_compute(
            cache=cache_by_date, key=reference_date, compute_function=compute
        )

    @classmethod
    def get_product_basket_size_equivalence_objects_by_product(cls, cache: dict):
        def compute():
            result = {}
            for equivalence in ProductBasketSizeEquivalence.objects.select_related(
                "product"
            ):
                result.setdefault(equivalence.product, []).append(equivalence)
            return result

        return get_from_cache_or_compute(
            cache=cache,
            key="product_basket_size_equivalence_objects_by_product",
            compute_function=compute,
        )

    @classmethod
    def get_coop_share_transaction_by_member_id(cls, cache: dict, member_id: str):
        def compute():
            result: dict[str, list[CoopShareTransaction]] = {}
            for transaction in CoopShareTransaction.objects.order_by("valid_at"):
                result.setdefault(str(transaction.member_id), []).append(transaction)
            return result

        return get_from_cache_or_compute(
            cache=cache,
            key="coop_share_transaction_by_member_id",
            compute_function=compute,
        ).get(member_id, [])

    @classmethod
    def get_member_ids_with_bread_delivery_in_week(
        cls, cache: dict, year: int, delivery_week: int
    ) -> set[str]:
        def compute():
            deliveries = BreadDelivery.objects.filter(
                year=year, delivery_week=delivery_week
            )
            return set(deliveries.values_list("subscription__member_id", flat=True))

        member_ids_by_week = get_from_cache_or_compute(
            cache, "member_ids_with_bread_delivery_by_week", lambda: {}
        )
        return get_from_cache_or_compute(
            member_ids_by_week, (year, delivery_week), compute
        )

    @classmethod
    def get_active_breads_by_delivery_day(
        cls, cache: dict, year: int, delivery_week: int
    ) -> dict[int, list[Bread]]:
        """The active breads baked on each delivery day of the week, by name."""

        def compute():
            breads_by_delivery_day = {}
            for entry in (
                AvailableBreadsForDeliveryDay.objects.filter(
                    year=year, delivery_week=delivery_week, bread__is_active=True
                )
                .select_related("bread")
                .prefetch_related("bread__contents__ingredient")
                .order_by("bread__name")
            ):
                breads_by_delivery_day.setdefault(entry.delivery_day, []).append(
                    entry.bread
                )
            return breads_by_delivery_day

        breads_by_week = get_from_cache_or_compute(
            cache, "active_breads_by_delivery_day_by_week", lambda: {}
        )
        return get_from_cache_or_compute(breads_by_week, (year, delivery_week), compute)
