import csv

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpResponse
from django.urls import reverse_lazy
from django.views.generic import TemplateView, View

from tapir.coop.services.member_number_service import MemberNumberService
from tapir.subscriptions.filters import SubscriptionListFilter
from tapir.subscriptions.views.subscription_list import SubscriptionListApiView
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.utils import format_date, get_now


class ContractUpdatesView(PermissionRequiredMixin, TemplateView):
    permission_required = Permission.Accounts.MANAGE
    template_name = "wirgarten/subscription/contract_updates.html"


class ExportSubscriptionList(PermissionRequiredMixin, View):
    """
    Exports the filtered subscriptions to csv
    """

    permission_required = Permission.Accounts.VIEW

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
        return SubscriptionListApiView.build_queryset(cache=self.cache)

    def get_filterset_class(self):
        return SubscriptionListFilter

    def get_success_url(self):
        return reverse_lazy("subscription_list")
