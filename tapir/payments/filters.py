"""Filter set for the combined list "Zahlungen & Auszahlungen".

An administrator looks for a payment or credit payout by member, month, period, status, type or free
text and orders the list; ``o`` orders like on the contract page.
"""

from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from django_filters import CharFilter, ChoiceFilter, FilterSet, ModelChoiceFilter

from tapir.coop.services.german_name_sort_service import GermanNameSortService
from tapir.core.filters.secondary_ordering_filter import SecondaryOrderingFilter
from tapir.invoice.filters import MONTH_CHOICES
from tapir.payments.config import PAYMENT_TYPE_CREDIT_PAYOUT
from tapir.wirgarten.models import GrowingPeriod, Member, Payment

PAYMENT_STATUS_FILTER_CHOICES = [
    (Payment.PaymentStatus.OPEN, _("Offen")),
    (Payment.PaymentStatus.EXPORTED, _("An Bank gemeldet")),
    (Payment.PaymentStatus.PAID, _("Bezahlt")),
]

PAYMENT_TYPE_LABELS = {
    "payment_type_solidarity_contribution": _("Solidarbeitrag"),
    "payment_type_delivery_charge": _("Lieferzuschlag"),
    "payment_type_association_membership": _("Vereinsmitgliedschaft"),
    PAYMENT_TYPE_CREDIT_PAYOUT: _("Auszahlung"),
}


def get_payment_type_label(payment_type: str) -> str:
    """
    The UI label of a payment type.

    Some sources store a technical string (see the monthly payment builders), while coop shares and
    the product types are readable already; unknown values stay as they are. The labels are lazy
    translations, so they are resolved here - joining them (``", ".join``) or handing them to code
    that expects ``str`` fails otherwise.
    """
    label = PAYMENT_TYPE_LABELS.get(payment_type)
    return payment_type if label is None else str(label)


PAYMENT_COMPUTED_ORDERINGS = {
    "invoice_total",
    "credit_total",
    "credit_note_number",
    "credit_purpose",
}


class PaymentOrderingFilter(SecondaryOrderingFilter):
    """Sorting for the payment list.

    The amount columns are computed per payment (invoice items and credit notes), so the view
    sorts them in Python after the filter ran. This filter leaves the queryset alone for those
    values: ``order_by`` would fail on a field that does not exist in the database.
    """

    def filter(self, queryset, value):
        if value and value[0].lstrip("-") in PAYMENT_COMPUTED_ORDERINGS:
            return queryset
        return super().filter(queryset, value)


class MemberPaymentFilter(FilterSet):
    """
    Filter set for the payments of all members.

    This is the member level next to the transaction list: a transaction groups the payments of one
    export, while an administrator looking at a single invoice wants the individual payments behind
    it - which is what this list shows, filtered by member and period.
    """

    def __init__(self, data=None, *args, kind="payments", **kwargs):
        super().__init__(data, *args, **kwargs)
        # A free text lookup on the technical type string was unusable in practice: nobody knows
        # whether a payment is called "Ernteanteil" or "payment_type_solidarity_contribution". The
        # dropdown offers exactly the types that occur. The tab already pins the rows, so the type
        # filter must not offer a type whose rows never appear here: "Zahlungen" omits the credit
        # payouts, "Auszahlungen" offers only them.
        self.filters["type"].extra["choices"] = [
            (value, get_payment_type_label(value))
            for value in Payment.objects.order_by("type")
            .values_list("type", flat=True)
            .distinct()
            if value
            and (
                value == PAYMENT_TYPE_CREDIT_PAYOUT
                if kind == "payouts"
                else value != PAYMENT_TYPE_CREDIT_PAYOUT
            )
        ]
        self.filters["year"].extra["choices"] = [
            (year.year, str(year.year))
            for year in Payment.objects.dates("due_date", "year", order="DESC")
        ]

    member = ModelChoiceFilter(
        label=_("Mitglied"),
        field_name="mandate_ref__member",
        queryset=GermanNameSortService.annotate_queryset_with_sort_keys(
            Member.objects.all(), ["last_name", "first_name"], cache={}
        ).order_by("last_name_sort_key", "first_name_sort_key", "member_no"),
    )
    period = ModelChoiceFilter(
        label=_("Vertragsperiode"),
        queryset=GrowingPeriod.objects.order_by("-start_date"),
        method="filter_period",
    )
    month = ChoiceFilter(label=_("Monat"), choices=MONTH_CHOICES, method="filter_month")
    year = ChoiceFilter(
        label=_("Jahr"), field_name="due_date", lookup_expr="year", choices=[]
    )
    status = ChoiceFilter(label=_("Status"), choices=PAYMENT_STATUS_FILTER_CHOICES)
    type = ChoiceFilter(label=_("Zahlungstyp"), choices=[])
    search = CharFilter(
        label=_("Suche"),
        method="filter_search",
    )
    o = PaymentOrderingFilter(
        label=_("Sortierung"),
        initial=None,
        default_ordering=("-created_at", "-id"),
        secondary_ordering=("id",),
        choices=(
            ("-invoice_number", "⮟ Rechnungsnr."),
            ("invoice_number", "⮝ Rechnungsnr."),
            ("-credit_note_number", "⮟ Gutschriftsnr."),
            ("credit_note_number", "⮝ Gutschriftsnr."),
            ("-mandate_ref__member__last_name", "⮟ Name"),
            ("mandate_ref__member__last_name", "⮝ Name"),
            ("-due_date", "⮟ Fällig am"),
            ("due_date", "⮝ Fällig am"),
            ("-transaction__month", "⮟ Export"),
            ("transaction__month", "⮝ Export"),
            ("-subscription_payment_range_start", "⮟ Zeitraum"),
            ("subscription_payment_range_start", "⮝ Zeitraum"),
            ("-type", "⮟ Zahlungstyp"),
            ("type", "⮝ Zahlungstyp"),
            ("-credit_purpose", "⮟ Verwendungszweck"),
            ("credit_purpose", "⮝ Verwendungszweck"),
            ("-invoice_total", "⮟ Zahlungsbetrag"),
            ("invoice_total", "⮝ Zahlungsbetrag"),
            ("-credit_total", "⮟ Auszahlungsbetrag"),
            ("credit_total", "⮝ Auszahlungsbetrag"),
            ("-status", "⮟ Status"),
            ("status", "⮝ Status"),
            ("-mandate_ref__ref", "⮟ Mandatsreferenz"),
            ("mandate_ref__ref", "⮝ Mandatsreferenz"),
        ),
    )

    class Meta:
        model = Payment
        fields = ["search", "member", "period", "month", "year", "status", "type", "o"]

    def filter_period(self, queryset, name, value):
        return queryset.filter(
            Q(
                subscription_payment_range_start__lte=value.end_date,
                subscription_payment_range_end__gte=value.start_date,
            )
            | Q(
                subscription_payment_range_start__isnull=True,
                due_date__range=(value.start_date, value.end_date),
            )
        )

    def filter_month(self, queryset, name, value):
        return queryset.filter(due_date__month=int(value))

    def filter_search(self, queryset, name, value):
        return queryset.filter(
            Q(mandate_ref__member__first_name__icontains=value)
            | Q(mandate_ref__member__last_name__icontains=value)
            | Q(mandate_ref__member__email__icontains=value)
            | Q(mandate_ref__member__iban__icontains=value)
            | Q(member_credit__purpose__icontains=value)
            | Q(member_credit__comment__icontains=value)
            | Q(type__icontains=value)
        ).distinct()
