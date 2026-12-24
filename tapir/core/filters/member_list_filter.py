from datetime import timedelta

from dateutil.relativedelta import relativedelta
from django.db import models
from django.db.models import ExpressionWrapper, F, OuterRef, QuerySet, Subquery
from django.db.models.functions import TruncMonth
from django.forms.widgets import Select
from django_filters import (
    BooleanFilter,
    CharFilter,
    ChoiceFilter,
    FilterSet,
    ModelChoiceFilter,
)

from tapir.accounts.services.email_verification_service import (
    EmailVerificationService,
)
from tapir.associations.models import AssociationMembershipType
from tapir.associations.services.association_deposit_annotator import (
    AssociationDepositAnnotator,
)
from tapir.associations.services.association_deposit_settings import (
    association_deposits_enabled,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.german_name_sort_service import GermanNameSortService
from tapir.coop.services.member_search_service import MemberSearchService
from tapir.core.filters.secondary_ordering_filter import SecondaryOrderingFilter
from tapir.solidarity_contribution.services.member_solidarity_contribution_service import (
    MemberSolidarityContributionService,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import Member, MemberPickupLocation, PickupLocation
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import (
    get_today,
    legal_status_is_association,
    legal_status_is_cooperative,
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


class ContractStatusFilterState(models.TextChoices):
    HIDDEN = "hidden"
    DISABLED = "disabled"
    ENABLED = "enabled"


class MemberListFilter(FilterSet):
    ORDERING_CHOICES = (
        ("member_no", "Mitgliedsnummer"),
        ("first_name_sort_key", "Vorname"),
        ("last_name_sort_key", "Nachname"),
        ("email", "E-Mail-Adresse"),
        ("organisation_entry_date", "Eintritt"),
        ("organisation_exit_date", "Ausstieg"),
        ("coop_shares_total_value", "Geschäftsguthaben"),
        ("monthly_payment", "Umsatz/Monat"),
        (
            MemberSolidarityContributionService.ANNOTATION_CURRENT_MEMBER_CONTRIBUTION,
            "Solidarbeitrag",
        ),
    )
    COOPERATIVE_MEMBERSHIP_TYPE_CHOICES = (
        ("mitglied", "Reguläre Mitglieder"),
        ("foerdermitglied", "Fördermitglieder (ohne Produktverträge)"),
        ("student", "Befreit (ohne Genossenschaftsanteile)"),
        ("nicht-mitglied", "Nicht befreit (ohne Genossenschaftsanteile)"),
    )
    DEPOSIT_STATUS_CHOICES = (
        ("outstanding", "Vereinbarte Einlage noch offen"),
        ("requested", "Individuelle Vereinbarung erbeten"),
    )

    search = CharFilter(method="filter_search", label="Suche")
    pickup_location = ModelChoiceFilter(
        label="Abholort",
        queryset=PickupLocation.objects.order_by("name"),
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
        label="Mitgliedschafts-Typ", method="filter_membership_type"
    )
    deposit_status = ChoiceFilter(
        label="Einlagenstatus",
        choices=DEPOSIT_STATUS_CHOICES,
        method="filter_deposit_status",
    )
    o = SecondaryOrderingFilter(
        label="Sortierung",
        fields={field: field for field, _ in ORDERING_CHOICES},
        default_ordering=("-organisation_entry_date",),
        secondary_ordering=("member_no", "last_name_sort_key", "id"),
    )

    def __init__(self, data=None, *args, cache: dict, **kwargs):
        self.cache = cache
        self.show_deposits = association_deposits_enabled(cache=cache)
        super().__init__(data, *args, **kwargs)

        if not self.show_deposits:
            del self.filters["deposit_status"]
        if (
            self.get_contract_status_filter_state(cache=cache)
            != ContractStatusFilterState.ENABLED
        ):
            del self.filters["contract_status"]

        membership_type_choices = self.get_membership_type_choices(cache=cache)
        if membership_type_choices:
            self.filters["membership_type"].extra["choices"] = membership_type_choices
        else:
            del self.filters["membership_type"]

    @staticmethod
    def get_contract_status_filter_state(cache: dict) -> ContractStatusFilterState:
        if get_parameter_value(
            ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
        ):
            return ContractStatusFilterState.HIDDEN
        if (
            TapirCache.get_first_growing_period_starting_after(
                reference_date=get_today(cache=cache), cache=cache
            )
            is None
        ):
            return ContractStatusFilterState.DISABLED
        return ContractStatusFilterState.ENABLED

    @classmethod
    def get_membership_type_choices(cls, cache: dict) -> list[tuple[str, str]]:
        if legal_status_is_cooperative(cache=cache):
            return list(cls.COOPERATIVE_MEMBERSHIP_TYPE_CHOICES)

        if not legal_status_is_association(cache=cache):
            return []

        choices = [
            (membership_type.id, membership_type.name)
            for membership_type in AssociationMembershipType.objects.order_by("name")
        ]
        if not AssociationMembershipType.objects.filter(
            is_supporting_membership=True, deleted=False
        ).exists():
            choices.append(cls.COOPERATIVE_MEMBERSHIP_TYPE_CHOICES[1])
        choices.append(("no_membership", "Nicht Mitglied"))
        return choices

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
        latest_pickup_location_subquery = Subquery(
            MemberPickupLocation.objects.filter(
                member_id=OuterRef("id"),
                valid_from__lte=get_today(cache=self.cache),
            )
            .order_by("-valid_from")[:1]
            .values("id")
        )

        return queryset.filter(
            memberpickuplocation__id=latest_pickup_location_subquery,
            memberpickuplocation__pickup_location_id=value,
        )

    def filter_email_verified(self, queryset, name, value):
        verified_keycloak_ids = EmailVerificationService.get_verified_keycloak_ids()
        if value:
            return queryset.filter(keycloak_id__in=verified_keycloak_ids)
        return queryset.exclude(keycloak_id__in=verified_keycloak_ids)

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
