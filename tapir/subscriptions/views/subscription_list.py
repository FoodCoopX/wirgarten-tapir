from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import QuerySet, Sum
from django.views.generic import TemplateView
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import permissions, status
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from tapir.accounts.permissions import HasAccountsViewPermission
from tapir.configuration.parameter import get_parameter_value
from tapir.core.types import SelectOption
from tapir.subscriptions.filters import SubscriptionListFilter
from tapir.subscriptions.serializers import (
    SubscriptionListConfigSerializer,
    SubscriptionListPageSerializer,
)
from tapir.subscriptions.services.admin_subscription_change_member_data_builder import (
    AdminSubscriptionChangeMemberDataBuilder,
)
from tapir.subscriptions.services.subscription_list_row_builder import (
    SubscriptionListRowBuilder,
)
from tapir.subscriptions.services.subscription_price_calculator import (
    SubscriptionPriceCalculator,
)
from tapir.subscriptions.types import (
    ProductSelectOption,
    SubscriptionListConfig,
    SubscriptionListPage,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import (
    Member,
    PickupLocation,
    Product,
    ProductType,
    Subscription,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import get_today


class SubscriptionListView(PermissionRequiredMixin, TemplateView):
    permission_required = Permission.Accounts.VIEW
    template_name = "subscriptions/subscription_list.html"


class SubscriptionListApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasAccountsViewPermission]

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        parameters=[
            OpenApiParameter(name="limit", type=int, required=True),
            OpenApiParameter(name="offset", type=int, required=True),
            OpenApiParameter(name="period", type=str),
            OpenApiParameter(name="search", type=str),
            OpenApiParameter(name="member", type=str),
            OpenApiParameter(name="pickup_location", type=str),
            OpenApiParameter(name="product__type", type=str),
            OpenApiParameter(
                name="price_mode",
                type=str,
                enum=[value for value, _ in Subscription.PriceMode.choices],
            ),
            OpenApiParameter(name="product", type=str),
            OpenApiParameter(
                name="membership_type",
                type=str,
                enum=[
                    value for value, _ in SubscriptionListFilter.MEMBERSHIP_TYPE_CHOICES
                ],
            ),
            OpenApiParameter(name="show_only_trial_period", type=OpenApiTypes.BOOL),
            OpenApiParameter(
                name="show_only_price_override_zero", type=OpenApiTypes.BOOL
            ),
            OpenApiParameter(name="show_only_ended_contracts", type=OpenApiTypes.BOOL),
            OpenApiParameter(
                name="show_only_manual_trial_period", type=OpenApiTypes.BOOL
            ),
            OpenApiParameter(
                name="o",
                type=str,
                enum=[value for value, _ in SubscriptionListFilter.ORDERING_CHOICES],
            ),
        ],
        responses={200: SubscriptionListPageSerializer},
    )
    def get(self, request):
        filterset = SubscriptionListFilter(
            request.query_params,
            queryset=self.build_queryset(cache=self.cache),
            cache=self.cache,
        )
        if not filterset.is_valid():
            return Response(filterset.errors, status=status.HTTP_400_BAD_REQUEST)

        subscriptions = filterset.qs
        pagination = LimitOffsetPagination()
        page = pagination.paginate_queryset(subscriptions, request)

        filtered_member = self.get_filtered_member(
            member_id=filterset.form.cleaned_data["member"]
        )
        list_page = SubscriptionListPage(
            count=pagination.count,
            quantity_sum=subscriptions.aggregate(
                quantity_sum=Sum("quantity", default=0)
            )["quantity_sum"],
            filtered_member=(
                None
                if filtered_member is None
                else AdminSubscriptionChangeMemberDataBuilder.build_member_summary(
                    member=filtered_member, cache=self.cache
                )
            ),
            results=[
                SubscriptionListRowBuilder.build_row(
                    subscription=subscription, cache=self.cache
                )
                for subscription in page
            ],
        )
        return Response(SubscriptionListPageSerializer(list_page).data)

    @staticmethod
    def get_filtered_member(member_id: str) -> Member | None:
        if not member_id:
            return None
        return Member.objects.filter(id=member_id).first()

    @staticmethod
    def build_queryset(cache: dict) -> QuerySet[Subscription]:
        return SubscriptionPriceCalculator.annotate_subscriptions_queryset_with_monthly_price(
            queryset=Subscription.objects.select_related("member", "product__type"),
            reference_date=get_today(cache=cache),
        )


class SubscriptionListConfigApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasAccountsViewPermission]

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(responses={200: SubscriptionListConfigSerializer})
    def get(self, request):
        config = SubscriptionListConfig(
            default_period_id=SubscriptionListFilter.get_default_period_id(
                cache=self.cache
            ),
            periods=[
                SelectOption(id=period.id, label=str(period))
                for period in reversed(
                    TapirCache.get_all_growing_periods_ascending(cache=self.cache)
                )
            ],
            pickup_locations=[
                SelectOption(id=pickup_location.id, label=pickup_location.name)
                for pickup_location in PickupLocation.objects.order_by("name")
            ],
            product_types=[
                SelectOption(id=product_type.id, label=product_type.name)
                for product_type in ProductType.objects.order_by(
                    "order_in_bestellwizard"
                )
            ],
            products=[
                ProductSelectOption(
                    id=product.id, label=product.name, product_type_id=product.type_id
                )
                for product in Product.objects.order_by(
                    "type__order_in_bestellwizard", "name"
                )
            ],
            membership_types=[
                SelectOption(id=value, label=label)
                for value, label in SubscriptionListFilter.MEMBERSHIP_TYPE_CHOICES
            ],
            price_modes=[
                SelectOption(id=value, label=label)
                for value, label in Subscription.PriceMode.choices
            ],
            trial_period_enabled=get_parameter_value(
                ParameterKeys.TRIAL_PERIOD_ENABLED, cache=self.cache
            ),
        )
        return Response(SubscriptionListConfigSerializer(config).data)
