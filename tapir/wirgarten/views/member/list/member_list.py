from datetime import timedelta
from urllib.parse import parse_qs, urlencode

from dateutil.relativedelta import relativedelta
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db import models
from django.db.models import ExpressionWrapper, F, OuterRef, Subquery, QuerySet
from django.db.models.functions import TruncMonth
from django.forms.widgets import Select
from django.utils.translation import gettext_lazy as _
from django_filters import (
    BooleanFilter,
    CharFilter,
    ChoiceFilter,
    FilterSet,
    ModelChoiceFilter,
    OrderingFilter,
)
from django_filters.views import FilterView

from tapir.accounts.services.email_verification_service import (
    EmailVerificationService,
)
from tapir.associations.services.association_deposit_settings import (
    association_deposits_enabled,
)
from tapir.associations.models import AssociationMembershipType
from tapir.associations.services.association_deposit_annotator import (
    AssociationDepositAnnotator,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.german_name_sort_service import GermanNameSortService
from tapir.coop.services.member_search_service import MemberSearchService
from tapir.core.config import LEGAL_STATUS_COOPERATIVE, LEGAL_STATUS_ASSOCIATION
from tapir.core.services.organisation_entry_date_annotator import (
    OrganisationEntryDateAnnotator,
)
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.solidarity_contribution.services.member_solidarity_contribution_service import (
    MemberSolidarityContributionService,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import (
    Member,
    MemberPickupLocation,
    PickupLocation,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.member import (
    annotate_member_queryset_with_coop_shares_total_value,
    annotate_member_queryset_with_monthly_payment,
)
from tapir.wirgarten.utils import (
    get_today,
    legal_status_is_cooperative,
    legal_status_is_association,
    legal_status_is_company,
)


class ContractStatus(models.TextChoices):
    CONTRACT_RENEWED = "Contract Renewed", "Verträge verlängert"
    CONTRACT_CANCELLED = "Contract Cancelled", "Explizit nicht verlängert"
    UNDECIDED = "Undecided", "Keine Reaktion"


class ContractStatusFilter(ChoiceFilter):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cache = {}

    def filter(self, qs, value):
        if not value:
            return qs

        if value not in ContractStatus.values:
            raise ValueError(f"Unknown filter value: {value}")

        # Filter members with an active subscription which is not cancelled
        today = get_today(cache=self.cache)
        qs = qs.filter(
            subscription__start_date__lte=today,
            subscription__end_date__gte=today,
        )

        if value == ContractStatus.CONTRACT_RENEWED:
            qs = self.filter_contract_renewed(qs)
        elif value == ContractStatus.CONTRACT_CANCELLED:
            qs = self.filter_contract_cancelled(qs)
        elif value == ContractStatus.UNDECIDED:
            qs = self.filter_undecided(qs)

        return qs.distinct()

    def filter_contract_renewed(self, qs):
        # Get the upcoming growing period
        growing_period = TapirCache.get_first_growing_period_starting_after(
            reference_date=get_today(cache=self.cache), cache=self.cache
        )

        # Filter members with at least one subscription starting in the upcoming growing period
        return qs.filter(
            subscription__start_date__gte=growing_period.start_date,
            subscription__start_date__lte=growing_period.end_date,
        )

    @staticmethod
    def filter_contract_cancelled(qs):
        trial_period_end = ExpressionWrapper(
            TruncMonth(F("subscription__start_date"))
            + timedelta(
                days=30,
            ),
            output_field=models.DateField(),
        )

        return qs.annotate(trial_period_end=trial_period_end).filter(
            subscription__cancellation_ts__gt=F("trial_period_end"),
            subscription__cancellation_ts__isnull=False,
        )

    def filter_undecided(self, qs):
        growing_period = TapirCache.get_first_growing_period_starting_after(
            reference_date=get_today(cache=self.cache), cache=self.cache
        )

        # Calculate the trial period start date
        trial_period_start = get_today(cache=self.cache) + relativedelta(
            months=-1, day=1
        )

        # Filter members with no active subscriptions that started within the last month
        qs = qs.filter(subscription__start_date__lte=trial_period_start).exclude(
            subscription__cancellation_ts__isnull=False,
        )

        return qs.exclude(
            subscription__start_date__gte=growing_period.start_date,
            subscription__start_date__lte=growing_period.end_date,
        )


class MemberFilter(FilterSet):
    search = CharFilter(method="filter_search", label="Suche")
    pickup_location = ModelChoiceFilter(
        label="Abholort",
        queryset=PickupLocation.objects.all().order_by("name"),
        method="filter_pickup_location",
    )
    contract_status = ContractStatusFilter(
        label="Verträge verlängert",
        choices=ContractStatus.choices,
    )
    email_verified = BooleanFilter(
        label="Email verifiziert",
        method="filter_email_verified",
        widget=Select(choices=[("", "-----------"), (True, "Ja"), (False, "Nein")]),
    )
    membership_type = ChoiceFilter(
        label="Mitgliedschafts-Typ",
        method="filter_membership_type",
        choices=[
            ("mitglied", "Reguläre Mitglieder"),
            ("foerdermitglied", "Fördermitglieder (ohne Produktverträge)"),
            ("student", "Befreit (u.a. Student*innen)"),
            ("nicht-mitglied", "Weder Mitglied noch befreit"),
        ],
    )

    deposit_status = ChoiceFilter(
        label="Einlagenstatus",
        choices=[
            ("outstanding", "Vereinbarte Einlage noch offen"),
            ("requested", "Individuelle Vereinbarung erbeten"),
        ],
        method="filter_deposit_status",
    )

    o = OrderingFilter(
        label=_("Sortierung"),
        initial=0,
        choices=(
            ("-member_no", "⮟ Mitgliedsnummer"),
            ("member_no", "⮝ Mitgliedsnummer"),
            ("-first_name_sort_key", "⮟ Vorname"),
            ("first_name_sort_key", "⮝ Vorname"),
            ("-last_name_sort_key", "⮟ Nachname"),
            ("last_name_sort_key", "⮝ Nachname"),
            ("-email", "⮟ Email"),
            ("email", "⮝ Email"),
            ("organisation_entry_date", "⮝ Registriert am"),
            ("-organisation_entry_date", "⮟ Registriert am"),
            ("organisation_exit_date", "⮝ Registriert am"),
            ("-organisation_exit_date", "⮟ Registriert am"),
            ("coop_shares_total_value", "⮝ Genoanteile"),
            ("-coop_shares_total_value", "⮟ Genoanteile"),
            ("monthly_payment", "⮝ Umsatz"),
            ("-monthly_payment", "⮟ Umsatz"),
            (
                MemberSolidarityContributionService.ANNOTATION_CURRENT_MEMBER_CONTRIBUTION,
                "⮝ Solidarbeitrag",
            ),
            (
                "-"
                + MemberSolidarityContributionService.ANNOTATION_CURRENT_MEMBER_CONTRIBUTION,
                "⮟ Solidarbeitrag",
            ),
        ),
        required=True,
        empty_label=None,
    )

    def __init__(self, data=None, *args, **kwargs):
        self.cache = kwargs.pop("cache", {})
        self.show_deposits = kwargs.pop("show_deposits", False)

        if data is None:
            data = {"o": "-organisation_entry_date,-member_no,last_name_sort_key"}
        else:
            data = data.copy()

            if "o" not in data:
                data["o"] = "-organisation_entry_date,-member_no,last_name_sort_key"

            if "member_no" not in data["o"]:
                data["o"] += ",-member_no"

            if "last_name_sort_key" not in data["o"]:
                data["o"] += ",last_name_sort_key"

        super().__init__(data, *args, **kwargs)
        if not self.show_deposits:
            del self.filters["deposit_status"]

        if get_parameter_value(
            ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=self.cache
        ):
            del self.form.fields["contract_status"]
        elif (
            TapirCache.get_first_growing_period_starting_after(
                reference_date=get_today(cache=self.cache), cache=self.cache
            )
            is None
        ):
            w = self.form.fields["contract_status"].widget
            w.attrs["disabled"] = True
            w.attrs["title"] = "Es gibt noch keine neue Vertragsperiode!"

        if legal_status_is_association(cache=self.cache):
            choices = {
                membership_type.id: membership_type.name
                for membership_type in AssociationMembershipType.objects.order_by(
                    "name"
                )
            }
            if not AssociationMembershipType.objects.filter(
                is_supporting_membership=True, deleted=False
            ).exists():
                choices["foerdermitglied"] = "Fördermitglieder (ohne Produktverträge)"
            choices["no_membership"] = "Nicht Mitglied"
            self.form.fields["membership_type"].choices = choices
        if legal_status_is_company(cache=self.cache):
            del self.form.fields["membership_type"]

    def filter_queryset(self, queryset):
        queryset = GermanNameSortService.annotate_queryset_with_sort_keys(
            queryset, ["first_name", "last_name"], cache=self.cache
        )
        if self.show_deposits:
            queryset = AssociationDepositAnnotator.annotate_members(queryset)
        return super().filter_queryset(queryset)

    def filter_deposit_status(self, queryset: QuerySet[Member], name: str, value: str):
        if value == "requested":
            return queryset.filter(deposit_agreement_requested=True)
        return queryset.filter(
            deposit_agreed__gt=0, deposit_exported__lt=F("deposit_agreed")
        )

    def filter_search(self, queryset, name, value):
        return MemberSearchService.filter_queryset(
            queryset, search_value=value, cache=self.cache
        )

    def filter_pickup_location(self, queryset, name, value):
        if value:
            # Subquery to get the latest MemberPickupLocation id for each Member
            today = get_today(cache=self.cache)
            latest_pickup_location_subquery = Subquery(
                MemberPickupLocation.objects.filter(
                    member_id=OuterRef("id"),  # references Member.id
                    valid_from__lte=today,
                )
                .order_by("-valid_from")[:1]
                .values("id")
            )

            # Filter queryset where MemberPickupLocation.id is in the subquery result and the pickup_location matches the value
            return queryset.filter(
                memberpickuplocation__id=latest_pickup_location_subquery,
                memberpickuplocation__pickup_location_id=value,
            )
        else:
            return queryset.all()

    def filter_email_verified(self, queryset, name, value):
        new_queryset = queryset.all()
        for member in queryset:
            if EmailVerificationService.is_user_email_verified(user=member) != value:
                new_queryset = new_queryset.exclude(id=member.id)
        return new_queryset

    def filter_membership_type(self, queryset, name, value):
        if legal_status_is_cooperative(cache=self.cache):
            if value == "mitglied":
                return queryset.filter(coop_shares_total_value__gt=0)
            if value == "foerdermitglied":
                return queryset.filter(coop_shares_total_value__gt=0).exclude(
                    id__in=self._get_ids_of_members_with_active_or_future_subscription()
                )

            queryset = queryset.filter(coop_shares_total_value__lte=0)
            if value == "student":
                return queryset.filter(is_student=True)
            if value == "nicht-mitglied":
                return queryset.filter(is_student=False)
        elif legal_status_is_association(cache=self.cache):
            if value == "foerdermitglied":
                queryset = queryset.exclude(
                    id__in=self._get_ids_of_members_with_active_or_future_subscription()
                )
            included_member_ids = set()
            for member in queryset:
                membership = TapirCache.get_member_association_membership_at_date(
                    cache=self.cache,
                    member=member,
                    reference_date=get_today(cache=self.cache),
                )
                if (
                    value == "no_membership"
                    and membership is None
                    or membership is not None
                    and value in ("foerdermitglied", membership.type_id)
                ):
                    included_member_ids.add(member.id)

            return queryset.filter(id__in=included_member_ids)

    def _get_ids_of_members_with_active_or_future_subscription(self) -> set[str]:
        return set(
            TapirCache.get_active_and_future_subscriptions_by_member_id(
                cache=self.cache, reference_date=get_today(cache=self.cache)
            ).keys()
        )


class MemberListView(PermissionRequiredMixin, FilterView):
    filterset_class = MemberFilter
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
        kwargs["cache"] = self.cache
        kwargs["show_deposits"] = association_deposits_enabled(cache=self.cache)
        return kwargs

    def get_queryset(self):
        queryset = super().get_queryset()

        today = get_today(cache=self.cache)
        queryset = annotate_member_queryset_with_monthly_payment(queryset, today)
        queryset = MemberPickupLocationGetter.annotate_member_queryset_with_pickup_location_id_at_date(
            queryset, today
        )
        queryset = MemberPickupLocationGetter.annotate_member_queryset_with_pickup_location_name_at_date(
            queryset, today
        )
        queryset = MemberSolidarityContributionService.annotate_member_queryset_with_current_contribution(
            queryset, today
        )
        queryset = MemberSolidarityContributionService.annotate_member_queryset_with_future_contribution(
            queryset, today
        )

        queryset = OrganisationEntryDateAnnotator.annotate_with_organisation_entry_date(
            queryset, cache=self.cache
        )
        queryset = OrganisationEntryDateAnnotator.annotate_with_organisation_exit_date(
            queryset, cache=self.cache
        )

        if legal_status_is_cooperative(cache=self.cache):
            queryset = annotate_member_queryset_with_coop_shares_total_value(
                queryset, cache=self.cache
            )

        return queryset
