from urllib.parse import parse_qs, urlencode

from django.contrib.auth.mixins import PermissionRequiredMixin
from django_filters.views import FilterView

from tapir.associations.services.association_deposit_settings import (
    association_deposits_enabled,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.core.config import LEGAL_STATUS_ASSOCIATION, LEGAL_STATUS_COOPERATIVE
from tapir.core.filters.member_list_filter import MemberListFilter
from tapir.core.views.member_list import MemberListApiView
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys


class MemberListView(PermissionRequiredMixin, FilterView):
    filterset_class = MemberListFilter
    permission_required = Permission.Accounts.VIEW
    template_name = "wirgarten/member/member_filter.html"
    paginate_by = 20
    model = Member

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cache = {}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filter_query = self.request.GET.urlencode()
        query_dict = parse_qs(filter_query)
        query_dict.pop("page", None)
        new_query_string = urlencode(query_dict, doseq=True)
        context["filter_query"] = new_query_string
        context["show_cooperative_content"] = (
            get_parameter_value(
                ParameterKeys.ORGANISATION_LEGAL_STATUS, cache=self.cache
            )
            == LEGAL_STATUS_COOPERATIVE
        )
        context["show_association_content"] = (
            get_parameter_value(
                ParameterKeys.ORGANISATION_LEGAL_STATUS, cache=self.cache
            )
            == LEGAL_STATUS_ASSOCIATION
        )
        context["show_deposits"] = association_deposits_enabled(cache=self.cache)
        context["cache"] = self.cache
        context["delivery_charge_enabled"] = get_parameter_value(
            key=ParameterKeys.DELIVERY_CHARGE_PER_PICKUP_LOCATION_ENABLED,
            cache=self.cache,
        )
        return context

    def get_filterset_kwargs(self, filterset_class):
        kwargs = super().get_filterset_kwargs(filterset_class)
        kwargs["data"] = self.request.GET
        kwargs["cache"] = self.cache
        return kwargs

    def get_queryset(self):
        return MemberListApiView.build_queryset(cache=self.cache)
