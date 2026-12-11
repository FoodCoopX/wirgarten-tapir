from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import QuerySet
from django.views.generic import TemplateView
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import permissions, status
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from tapir.accounts.permissions import HasAccountsViewPermission
from tapir.associations.services.association_deposit_settings import (
    association_deposits_enabled,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.core.filters.member_list_filter import (
    ContractStatus,
    MemberListFilter,
)
from tapir.core.serializers import MemberListConfigSerializer, MemberListPageSerializer
from tapir.core.services.member_list_row_builder import MemberListRowBuilder
from tapir.core.services.organisation_entry_date_annotator import (
    OrganisationEntryDateAnnotator,
)
from tapir.core.types import MemberListConfig, MemberListPage, SelectOption
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.solidarity_contribution.services.member_solidarity_contribution_service import (
    MemberSolidarityContributionService,
)
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import Member, PickupLocation
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.member import (
    annotate_member_queryset_with_coop_shares_total_value,
    annotate_member_queryset_with_monthly_payment,
)
from tapir.wirgarten.utils import (
    get_today,
    legal_status_is_association,
    legal_status_is_cooperative,
)


class MemberListView(PermissionRequiredMixin, TemplateView):
    permission_required = Permission.Accounts.VIEW
    template_name = "core/member_list.html"


class MemberListApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasAccountsViewPermission]

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        parameters=[
            OpenApiParameter(name="limit", type=int, required=True),
            OpenApiParameter(name="offset", type=int, required=True),
            OpenApiParameter(name="search", type=str),
            OpenApiParameter(name="pickup_location", type=str),
            OpenApiParameter(
                name="contract_status",
                type=str,
                enum=ContractStatus.values,
            ),
            OpenApiParameter(name="email_verified", type=OpenApiTypes.BOOL),
            OpenApiParameter(
                name="membership_type",
                type=str,
                description="One of the membership types of the list config",
            ),
            OpenApiParameter(
                name="deposit_status",
                type=str,
                enum=[value for value, _ in MemberListFilter.DEPOSIT_STATUS_CHOICES],
            ),
            OpenApiParameter(
                name="o",
                type=str,
                enum=[
                    f"{direction}{field}"
                    for field, _ in MemberListFilter.ORDERING_CHOICES
                    for direction in ("", "-")
                ],
            ),
        ],
        responses={200: MemberListPageSerializer},
    )
    def get(self, request):
        filterset = MemberListFilter(
            request.query_params,
            queryset=self.build_queryset(cache=self.cache),
            cache=self.cache,
        )
        if not filterset.is_valid():
            return Response(filterset.errors, status=status.HTTP_400_BAD_REQUEST)

        pagination = LimitOffsetPagination()
        page = pagination.paginate_queryset(filterset.qs, request)

        show_coop_shares = legal_status_is_cooperative(cache=self.cache)
        list_page = MemberListPage(
            count=pagination.count,
            results=[
                MemberListRowBuilder.build_row(
                    member=member,
                    show_coop_shares=show_coop_shares,
                    show_deposits=filterset.show_deposits,
                    cache=self.cache,
                )
                for member in page
            ],
        )
        return Response(MemberListPageSerializer(list_page).data)

    @staticmethod
    def build_queryset(cache: dict) -> QuerySet[Member]:
        today = get_today(cache=cache)
        queryset = annotate_member_queryset_with_monthly_payment(
            Member.objects.all(), reference_date=today
        )
        queryset = MemberPickupLocationGetter.annotate_member_queryset_with_pickup_location_id_at_date(
            queryset=queryset, reference_date=today
        )
        queryset = MemberPickupLocationGetter.annotate_member_queryset_with_pickup_location_name_at_date(
            queryset=queryset, reference_date=today
        )
        queryset = MemberSolidarityContributionService.annotate_member_queryset_with_current_contribution(
            queryset=queryset, reference_date=today
        )
        queryset = MemberSolidarityContributionService.annotate_member_queryset_with_future_contribution(
            queryset=queryset, reference_date=today
        )
        queryset = OrganisationEntryDateAnnotator.annotate_with_organisation_entry_date(
            queryset=queryset, cache=cache
        )
        queryset = OrganisationEntryDateAnnotator.annotate_with_organisation_exit_date(
            queryset=queryset, cache=cache
        )
        return annotate_member_queryset_with_coop_shares_total_value(
            queryset=queryset, cache=cache, reference_date=today
        )


class MemberListConfigApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasAccountsViewPermission]

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(responses={200: MemberListConfigSerializer})
    def get(self, request):
        config = MemberListConfig(
            is_cooperative=legal_status_is_cooperative(cache=self.cache),
            is_association=legal_status_is_association(cache=self.cache),
            show_deposits=association_deposits_enabled(cache=self.cache),
            delivery_charge_enabled=get_parameter_value(
                key=ParameterKeys.DELIVERY_CHARGE_PER_PICKUP_LOCATION_ENABLED,
                cache=self.cache,
            ),
            pickup_locations=[
                SelectOption(id=pickup_location.id, label=pickup_location.name)
                for pickup_location in PickupLocation.objects.order_by("name")
            ],
            membership_types=[
                SelectOption(id=value, label=label)
                for value, label in MemberListFilter.get_membership_type_choices(
                    cache=self.cache
                )
            ],
            deposit_statuses=[
                SelectOption(id=value, label=label)
                for value, label in MemberListFilter.DEPOSIT_STATUS_CHOICES
            ],
            contract_status_filter_state=MemberListFilter.get_contract_status_filter_state(
                cache=self.cache
            ),
            contract_statuses=[
                SelectOption(id=value, label=label)
                for value, label in ContractStatus.choices
            ],
        )
        return Response(MemberListConfigSerializer(config).data)
