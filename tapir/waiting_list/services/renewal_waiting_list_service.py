from collections import Counter

from django.db import transaction
from django.db.models import Q

from tapir.subscriptions.types import TapirOrder
from tapir.waiting_list.services.waiting_list_entry_confirmation_email_sender import (
    WaitingListEntryConfirmationEmailSender,
)
from tapir.waiting_list.services.waiting_list_entry_creator import (
    WaitingListEntryCreator,
)
from tapir.wirgarten.models import (
    GrowingPeriod,
    Member,
    ProductType,
    WaitingListEntry,
)
from tapir.wirgarten.service.products import (
    get_active_and_future_subscriptions,
    get_active_product_types,
    get_active_subscriptions,
    get_available_product_types,
)


class RenewalWaitingListService:
    """
    Lets members whose subscriptions can't be renewed, because the next growing period is full, join the waiting list
    with their current products.
    """

    @classmethod
    def is_member_waiting_for_product_type(
        cls, member: Member, product_type: ProductType
    ) -> bool:
        entry_belongs_to_member = Q(member=member) | Q(
            member__isnull=True, email=member.email
        )
        # Old entries have no wishes at all, they stand for the base product type
        entry_is_for_product_type = Q(product_wishes__product__type=product_type) | Q(
            product_wishes__isnull=True, pickup_location_wishes__isnull=True
        )
        return WaitingListEntry.objects.filter(
            entry_belongs_to_member, entry_is_for_product_type
        ).exists()

    @classmethod
    def can_member_join(
        cls, member: Member, growing_period: GrowingPeriod, cache: dict
    ) -> bool:
        # The start date of a waiting list entry can only be in a growing period that is available in the BestellWizard
        if not growing_period.is_available_in_bestell_wizard:
            return False

        if WaitingListEntry.objects.filter(member=member).exists():
            return False

        if (
            get_active_and_future_subscriptions(growing_period.start_date, cache=cache)
            .filter(member=member)
            .exists()
        ):
            return False

        base_product_type = (
            ProductType.objects.filter(must_be_subscribed_to=True)
            .order_by("name")
            .first()
        )
        if (
            base_product_type is None
            or base_product_type
            in get_available_product_types(growing_period.start_date, cache=cache)
        ):
            return False

        order = cls.build_order(
            member=member, growing_period=growing_period, cache=cache
        )
        return any(product.type_id == base_product_type.id for product in order)

    @classmethod
    def build_order(
        cls, member: Member, growing_period: GrowingPeriod, cache: dict
    ) -> TapirOrder:
        subscriptions = (
            get_active_subscriptions(cache=cache)
            .filter(
                member=member,
                product__deleted=False,
                product__type__in=get_active_product_types(
                    growing_period.start_date, cache=cache
                ),
            )
            .select_related("product__type")
        )

        order = Counter()
        for subscription in subscriptions:
            order[subscription.product] += subscription.quantity
        return dict(order)

    @classmethod
    @transaction.atomic
    def join(
        cls, member: Member, growing_period: GrowingPeriod, cache: dict
    ) -> WaitingListEntry:
        entry = WaitingListEntryCreator.create_entry_for_renewal(
            order=cls.build_order(
                member=member, growing_period=growing_period, cache=cache
            ),
            growing_period=growing_period,
            member=member,
            cache=cache,
        )
        WaitingListEntryConfirmationEmailSender.send_confirmation_mail(
            existing_member_id=member.id, entry=entry
        )
        return entry
