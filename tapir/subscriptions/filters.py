from django.db.models import OuterRef, Q, Subquery
from django.forms import CheckboxInput
from django.utils.translation import gettext_lazy as _
from django_filters import (
    BooleanFilter,
    CharFilter,
    ChoiceFilter,
    FilterSet,
    ModelChoiceFilter,
    OrderingFilter,
)

from tapir.coop.services.member_search_service import MemberSearchService
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import (
    GrowingPeriod,
    Member,
    MemberPickupLocation,
    PickupLocation,
    Product,
    ProductType,
    Subscription,
)
from tapir.wirgarten.service.member import (
    annotate_member_queryset_with_coop_shares_total_value,
)
from tapir.wirgarten.utils import get_today


class SecondaryOrderingFilter(OrderingFilter):
    """
    Orders by the secondary fields, in the direction of the primary field, when the primary field is equal.
    """

    def __init__(self, *args, secondary_ordering: tuple[str, ...], **kwargs):
        self.secondary_ordering = secondary_ordering
        super().__init__(*args, **kwargs)

    def filter(self, qs, value):
        if not value:
            return qs.order_by(
                "-created_at", *[f"-{field}" for field in self.secondary_ordering]
            )

        direction = "-" if value[0].startswith("-") else ""
        return qs.order_by(
            *[self.get_ordering_value(v) for v in value],
            *[f"{direction}{field}" for field in self.secondary_ordering],
        )


class SubscriptionListFilter(FilterSet):
    ORDERING_CHOICES = (
        ("-created_at", "⮟ Abgeschlossen am"),
        ("created_at", "⮝ Abgeschlossen am"),
        ("-member__member_no", "⮟ Mitgliedsnummer"),
        ("member__member_no", "⮝ Mitgliedsnummer"),
        ("-member__first_name", "⮟ Name"),
        ("member__first_name", "⮝ Name"),
        ("-member__email", "⮟ E-Mail-Adresse"),
        ("member__email", "⮝ E-Mail-Adresse"),
    )
    MEMBERSHIP_TYPE_CHOICES = (
        ("mitglied", "Reguläre Mitglieder"),
        ("student", "Befreit (u.a. Student*innen)"),
        ("nicht-mitglied", "Weder Mitglied noch befreit"),
    )

    period = ModelChoiceFilter(
        label=_("Vertragsperiode"),
        queryset=GrowingPeriod.objects.all().order_by("-start_date"),
        required=True,
    )
    search = CharFilter(label=_("Suche"), method="filter_search")
    member = CharFilter(label=_("Mitglied"), field_name="member_id")
    pickup_location = ModelChoiceFilter(
        label=_("Abholort"),
        queryset=PickupLocation.objects.all().order_by("name"),
        method="filter_pickup_location",
    )
    product__type = ModelChoiceFilter(
        label=_("Vertragsart"),
        queryset=ProductType.objects.all().order_by("order_in_bestellwizard"),
    )
    product = ModelChoiceFilter(label=_("Variante"), queryset=Product.objects.all())
    o = SecondaryOrderingFilter(
        label=_("Sortierung"),
        initial=None,
        choices=ORDERING_CHOICES,
        required=False,
        empty_label="",
        secondary_ordering=("member_id", "id"),
    )
    membership_type = ChoiceFilter(
        label="Mitgliedschafts-Typ",
        method="filter_membership_type",
        choices=MEMBERSHIP_TYPE_CHOICES,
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

    def __init__(self, data=None, *args, cache: dict, **kwargs):
        self.cache = cache

        data = {} if data is None else data.copy()
        if "period" not in data:
            data["period"] = self.get_default_period_id(cache=cache)

        super().__init__(data, *args, **kwargs)

    @staticmethod
    def get_default_period_id(cache: dict) -> str | None:
        period = TapirCache.get_growing_period_at_date(
            reference_date=get_today(cache=cache), cache=cache
        )
        if period is None:
            period = next(
                iter(TapirCache.get_all_growing_periods_ascending(cache=cache)), None
            )
        return None if period is None else period.id

    def filter_search(self, queryset, name, value):
        return queryset.filter(
            member__in=MemberSearchService.filter_queryset(
                Member.objects.all(), search_value=value, cache=self.cache
            )
        )

    def filter_pickup_location(self, queryset, name, value):
        if not value:
            return queryset

        latest_pickup_location_subquery = Subquery(
            MemberPickupLocation.objects.filter(
                member_id=OuterRef("member_id"),
                valid_from__lte=get_today(cache=self.cache),
            )
            .order_by("-valid_from")[:1]
            .values("id")
        )

        return queryset.filter(
            member__memberpickuplocation__id=latest_pickup_location_subquery,
            member__memberpickuplocation__pickup_location_id=value,
        )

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
        today = get_today(cache=self.cache)
        return (
            queryset.filter(end_date__lt=today)
            if value
            else queryset.filter(end_date__gte=today)
        )

    def filter_membership_type(self, queryset, name, value):
        queryset = annotate_member_queryset_with_coop_shares_total_value(
            queryset, outer_ref="member__id", cache=self.cache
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
