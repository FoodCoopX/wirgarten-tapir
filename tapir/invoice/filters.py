"""Filter set for the invoice admin list, modelled after the contract list.

An administrator looks for an invoice by member, growing period, month or status; ``o`` orders
the list. The resulting URL has the same shape as a filtered contract list
(``?member=…&period=…&o=…``), so it can be shared or linked from somewhere else.
"""

import datetime

from django.utils.formats import date_format
from django.utils.translation import gettext_lazy as _
from django_filters import ChoiceFilter, FilterSet, ModelChoiceFilter

from tapir.coop.services.german_name_sort_service import GermanNameSortService
from tapir.core.filters.secondary_ordering_filter import SecondaryOrderingFilter
from tapir.invoice.config import (
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_SENT,
    OPTIONS_INVOICE_DOCUMENT_TYPE,
    OPTIONS_INVOICE_STATUS,
)
from tapir.invoice.models import Invoice
from tapir.wirgarten.models import GrowingPeriod, Member

MONTH_CHOICES = [
    (month, date_format(datetime.date(year=2000, month=month, day=1), "F"))
    for month in range(1, 13)
]

STATUS_FILTER_VALUES = {
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_SENT,
}


class InvoiceFilter(FilterSet):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The dropdown offers exactly the years that occur, newest first; there is no point in
        # offering empty years.
        self.filters["year"].extra["choices"] = [
            (year.year, str(year.year))
            for year in Invoice.objects.dates("period_start", "year", order="DESC")
        ]

    member = ModelChoiceFilter(
        label=_("Mitglied"),
        queryset=GermanNameSortService.annotate_queryset_with_sort_keys(
            Member.objects.all(), ["last_name", "first_name"]
        ).order_by("last_name_sort_key", "first_name_sort_key", "member_no"),
    )
    period = ModelChoiceFilter(
        label=_("Vertragsperiode"),
        field_name="growing_period",
        queryset=GrowingPeriod.objects.order_by("-start_date"),
    )
    month = ChoiceFilter(label=_("Monat"), choices=MONTH_CHOICES, method="filter_month")
    year = ChoiceFilter(
        label=_("Jahr"), field_name="period_start", lookup_expr="year", choices=[]
    )
    status = ChoiceFilter(
        label=_("Status"),
        choices=[
            (value, label)
            for value, label in OPTIONS_INVOICE_STATUS
            if value in STATUS_FILTER_VALUES
        ],
    )
    document_type = ChoiceFilter(
        label=_("Typ"),
        choices=[(value, label) for value, label in OPTIONS_INVOICE_DOCUMENT_TYPE],
    )
    o = SecondaryOrderingFilter(
        label=_("Sortierung"),
        initial=None,
        default_ordering=("-created_at", "-id"),
        secondary_ordering=("id",),
        choices=(
            ("-period_start", "⮟ Leistungszeitraum"),
            ("period_start", "⮝ Leistungszeitraum"),
            ("-invoice_date", "⮟ Rechnungsdatum"),
            ("invoice_date", "⮝ Rechnungsdatum"),
            ("-sent_at", "⮟ Versendet am"),
            ("sent_at", "⮝ Versendet am"),
            ("-status", "⮟ Status"),
            ("status", "⮝ Status"),
            ("-number", "⮟ Rechnungsnummer"),
            ("number", "⮝ Rechnungsnummer"),
            ("-member__last_name", "⮟ Name"),
            ("member__last_name", "⮝ Name"),
            ("-invoice_total", "⮟ Rechnungsbetrag"),
            ("invoice_total", "⮝ Rechnungsbetrag"),
            ("-credit_note_total", "⮟ Gutschriftsbetrag"),
            ("credit_note_total", "⮝ Gutschriftsbetrag"),
            ("-item_count", "⮟ Positionen"),
            ("item_count", "⮝ Positionen"),
        ),
    )

    class Meta:
        model = Invoice
        fields = [
            "member",
            "period",
            "month",
            "year",
            "status",
            "document_type",
            "o",
        ]

    def filter_month(self, queryset, name, value):
        return queryset.filter(period_start__month=int(value))
