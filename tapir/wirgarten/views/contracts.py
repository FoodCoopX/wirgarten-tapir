import csv
from urllib.parse import parse_qs, urlencode

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import OuterRef, Q, Subquery, Sum
from django.forms import CheckboxInput
from django.http import HttpResponse
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView, View
from django_filters import BooleanFilter, FilterSet, ModelChoiceFilter, ChoiceFilter
from django_filters.views import FilterView

from tapir.bidding_round.services.bidding_round_subscription_price_service import (
    BiddingRoundSubscriptionPriceService,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.german_name_sort_service import GermanNameSortService
from tapir.coop.services.member_number_service import MemberNumberService
from tapir.subscriptions.services.subscription_price_calculator import (
    SubscriptionPriceCalculator,
)
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import (
    GrowingPeriod,
    Member,
    MemberPickupLocation,
    PickupLocation,
    Product,
    ProductType,
    Subscription,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.member import (
    annotate_member_queryset_with_coop_shares_total_value,
)
from tapir.wirgarten.utils import format_date, get_now, get_today
from tapir.wirgarten.views.filters import SecondaryOrderingFilter


class ContractUpdatesView(PermissionRequiredMixin, TemplateView):
    permission_required = Permission.Accounts.MANAGE
    template_name = "wirgarten/subscription/contract_updates.html"


class SubscriptionListFilter(FilterSet):
    """
    Filter set for the subscription list view
    """

    period = ModelChoiceFilter(
        label=_("Vertragsperiode"),
        queryset=GrowingPeriod.objects.all().order_by("-start_date"),
        required=True,
    )
    member = ModelChoiceFilter(
        label=_("Mitglied"),
        queryset=GermanNameSortService.annotate_queryset_with_sort_keys(
            Member.objects.all(), ["last_name", "first_name"], cache={}
        ).order_by("last_name_sort_key", "first_name_sort_key", "member_no"),
    )
    pickup_location = ModelChoiceFilter(
        label=_("Abholort"),
        queryset=PickupLocation.objects.all().order_by("name"),
        method="filter_pickup_location",
    )
    product__type = ModelChoiceFilter(
        label=_("Produktanteil"),
        queryset=ProductType.objects.all().order_by("order_in_bestellwizard"),
    )
    price_mode = ChoiceFilter(
        label=_("Vertragsart"),
        choices=Subscription.PriceMode.choices,
    )
    product = ModelChoiceFilter(label=_("Variante"), queryset=Product.objects.all())
    o = SecondaryOrderingFilter(
        label=_("Sortierung"),
        initial=None,
        choices=(
            ("-created_at", "⮟ Abgeschlossen am"),
            ("created_at", "⮝ Abgeschlossen am"),
            ("-member__member_no", "⮟ Mitgliedsnummer"),
            ("member__member_no", "⮝ Mitgliedsnummer"),
            ("-member__first_name", "⮟ Name"),
            ("member__first_name", "⮝ Name"),
        ),
        required=False,
        empty_label="",
        secondary_ordering="member_id",
    )
    membership_type = ChoiceFilter(
        label="Mitgliedschafts-Typ",
        method="filter_membership_type",
        choices=[
            ("mitglied", "Reguläre Mitglieder"),
            ("student", "Befreit (u.a. Student*innen)"),
            ("nicht-mitglied", "Weder Mitglied noch befreit"),
        ],
    )
    show_only_trial_period = BooleanFilter(
        label=_("Nur Verträge in der Probezeit anzeigen"),
        field_name="show_only_trial_period",
        method="filter_show_only_trial_period",
        widget=CheckboxInput,
    )
    show_only_price_override_zero = BooleanFilter(
        label=_("Nur Beitragsbefreite Verträge anzeigen"),
        field_name="show_only_price_override_zero",
        method="filter_show_only_price_override_zero",
        widget=CheckboxInput,
    )
    show_only_ended_contracts = BooleanFilter(
        label=_("Innerhalb der Vertragsperiode beendete Verträge anzeigen"),
        field_name="show_only_ended_contracts",
        method="filter_show_only_ended_contracts",
        widget=CheckboxInput,
    )
    show_only_manual_trial_period = BooleanFilter(
        label=_(
            "Nur Verträge mit manuell deaktivierter Probezeit oder manuell festgelegter Probezeit-Dauer anzeigen"
        ),
        field_name="show_only_manual_trial_period",
        method="filter_show_only_manual_trial_period",
        widget=CheckboxInput,
    )

    class Meta:
        model = Subscription
        fields = []

    def __init__(self, data=None, *args, **kwargs):
        self.cache = {}

        if data is None:
            data = {"period": self.get_default_period_filter_value()}
        else:
            data = data.copy()
            if "period" not in data:
                data["period"] = self.get_default_period_filter_value()

        super(SubscriptionListFilter, self).__init__(data, *args, **kwargs)

    @staticmethod
    def get_default_period_filter_value():
        today = get_today()
        growing_periods = GrowingPeriod.objects.filter(
            start_date__lte=today, end_date__gte=today
        )
        if not growing_periods.exists():
            return GrowingPeriod.objects.order_by("start_date").first()

        return growing_periods.first().id

    def filter_pickup_location(self, queryset, name, value):
        if value:
            # Subquery to get the latest MemberPickupLocation id for each Member
            latest_pickup_location_subquery = Subquery(
                MemberPickupLocation.objects.filter(
                    member_id=OuterRef("member_id"),  # references Member.id
                    valid_from__lte=get_today(),
                )
                .order_by("-valid_from")[:1]
                .values("id")
            )

            # Filter queryset where MemberPickupLocation.id is in the subquery result and the pickup_location matches the value
            return queryset.filter(
                member__memberpickuplocation__id=latest_pickup_location_subquery,
                member__memberpickuplocation__pickup_location_id=value,
            )
        else:
            return queryset

    def filter_show_only_trial_period(self, queryset, name, value):
        if not value:
            return queryset

        today = get_today(cache=self.cache)
        included_ids = [
            subscription.id
            for subscription in queryset
            if TrialPeriodManager.is_contract_in_trial(
                contract=subscription, cache=self.cache, reference_date=today
            )
        ]
        return queryset.filter(id__in=included_ids)

    def filter_show_only_manual_trial_period(self, queryset, name, value):
        if not value:
            return queryset

        return queryset.filter(
            Q(trial_disabled=True) | Q(trial_end_date_override__isnull=False)
        )

    def filter_show_only_ended_contracts(self, queryset, name, value):
        today = get_today()
        return (
            queryset.filter(end_date__lt=today)
            if value
            else queryset.filter(end_date__gte=today)
        )

    def filter_membership_type(self, queryset, name, value):
        queryset = annotate_member_queryset_with_coop_shares_total_value(
            queryset, outer_ref="member__id"
        )

        if value == "mitglied":
            return queryset.filter(coop_shares_total_value__gt=0)

        queryset = queryset.filter(coop_shares_total_value__lte=0)
        if value == "student":
            return queryset.filter(member__is_student=True)
        if value == "nicht-mitglied":
            return queryset.filter(member__is_student=False)

    def filter_show_only_price_override_zero(self, queryset, name, value):
        if value:
            return queryset.filter(price_override=0)
        return queryset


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
        BiddingRoundSubscriptionPriceService.attach_monthly_prices(
            context["object_list"], cache=self.cache
        )

        return context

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
        queryset = filter_class(request.GET, queryset=self.get_queryset()).qs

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
