import csv
from urllib.parse import parse_qs, urlencode

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import Sum
from django.http import HttpResponse
from django.urls import reverse_lazy
from django.views.generic import TemplateView, View
from django_filters.views import FilterView

from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.member_number_service import MemberNumberService
from tapir.subscriptions.filters import SubscriptionListFilter
from tapir.subscriptions.services.subscription_price_calculator import (
    SubscriptionPriceCalculator,
)
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import Subscription
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import format_date, get_now, get_today


class ContractUpdatesView(PermissionRequiredMixin, TemplateView):
    permission_required = Permission.Accounts.MANAGE
    template_name = "wirgarten/subscription/contract_updates.html"


class SubscriptionListView(PermissionRequiredMixin, FilterView):
    """
    Lists all subscriptions
    """

    filterset_class = SubscriptionListFilter
    permission_required = Permission.Accounts.VIEW
    template_name = "wirgarten/subscription/subscription_filter.html"
    paginate_by = 20
    model = Subscription

    def __init__(self):
        super().__init__()
        self.cache = {}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filter_query = self.request.GET.urlencode()
        query_dict = parse_qs(filter_query)
        query_dict.pop("page", None)
        new_query_string = urlencode(query_dict, doseq=True)
        context["filter_query"] = new_query_string
        context["today"] = get_today(cache=self.cache)
        context["number_of_contracts"] = self.filterset.qs.count()
        context["quantity_sum"] = self.filterset.qs.aggregate(
            quantity_sum=Sum("quantity", default=0)
        )["quantity_sum"]

        subscriptions_trial_end_dates = {}
        if get_parameter_value(ParameterKeys.TRIAL_PERIOD_ENABLED, cache=self.cache):
            for subscription in self.object_list:
                if TrialPeriodManager.is_contract_in_trial(
                    subscription, cache=self.cache
                ):
                    subscriptions_trial_end_dates[subscription.id] = (
                        TrialPeriodManager.get_last_day_of_trial_period(
                            subscription, cache=self.cache
                        )
                    )
        context["subscriptions_trial_end_dates"] = subscriptions_trial_end_dates
        context["trial_period_enabled"] = get_parameter_value(
            ParameterKeys.TRIAL_PERIOD_ENABLED, cache=self.cache
        )
        context["cache"] = self.cache

        return context

    def get_filterset_kwargs(self, filterset_class):
        kwargs = super().get_filterset_kwargs(filterset_class)
        kwargs["cache"] = self.cache
        return kwargs

    def get_queryset(self):
        return self.get_queryset_external(cache=self.cache)

    @classmethod
    def get_queryset_external(cls, cache: dict):
        return SubscriptionPriceCalculator.annotate_subscriptions_queryset_with_monthly_price(
            queryset=Subscription.objects.order_by("-created_at"),
            reference_date=get_today(cache=cache),
        )


class ExportSubscriptionList(View):
    """
    Exports the filtered subscriptions to csv
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cache = {}

    def get(self, request, *args, **kwargs):
        # Get queryset based on filters and ordering
        filter_class = SubscriptionListFilter
        queryset = filter_class(
            request.GET, queryset=self.get_queryset(), cache=self.cache
        ).qs

        # Create response object with CSV content
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = (
            f'attachment; filename="Verträge_gefiltert_{get_now().strftime("%Y%m%d_%H%M%S")}.csv"'
        )
        writer = csv.writer(response, delimiter=";", quoting=csv.QUOTE_ALL)

        # Write header row
        writer.writerow(
            [
                "Mitgliedsnr.",
                "Vorname",
                "Nachname",
                "Email",
                "Telefon",
                "Abgeschlossen am",
                "Gekündigt am",
                "Vertragsbeginn",
                "Vertragsende",
                "Produkt",
                "Variante",
                "Abholort",
            ]
        )

        # Write data rows
        for sub in queryset:
            for _ in range(sub.quantity):
                writer.writerow(
                    [
                        MemberNumberService.format_member_number(
                            sub.member.member_no, cache=self.cache
                        ),
                        sub.member.first_name,
                        sub.member.last_name,
                        sub.member.email,
                        sub.member.phone_number,
                        format_date(sub.created_at),
                        format_date(sub.cancellation_ts),
                        format_date(sub.start_date),
                        format_date(sub.end_date),
                        sub.product.type.name,
                        sub.product.name,
                        (
                            sub.member.pickup_location.name
                            if sub.member.pickup_location
                            else ""
                        ),
                    ]
                )

        return response

    def get_queryset(self):
        return SubscriptionListView.get_queryset_external(
            cache=self.cache
        ).select_related("member")

    def get_filterset_class(self):
        return SubscriptionListFilter

    def get_success_url(self):
        return reverse_lazy("subscription_list")
