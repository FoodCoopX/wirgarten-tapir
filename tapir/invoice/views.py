"""Member and admin access to invoices.

Two access paths:

* the member area and the admin pages authorise through the **logged in user** (no token at all),
* the link from the mail carries a **signed token** and needs no login; it is valid for 30 days and
  is bound to exactly one invoice (see ``services/invoice_download_token_service``).

The whole app sits behind the ``INVOICE_ENABLED`` feature flag: while it is off, every page and
every endpoint answers 404, so an installation that does not invoice exposes nothing.

The admin views render their tables on the server. The member page is a template shell whose table
the invoice list island fills from the invoice API; it has no server rendered fallback and needs
JavaScript like the other React islands.
"""

import csv
import datetime
import io
import zipfile
from django.conf import settings
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import parse_qs, urlencode

from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse, QueryDict
from django.shortcuts import get_object_or_404
from django.db.models import Count, Q, Sum
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django_filters.views import FilterView
from django.views.generic import TemplateView, View
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from tapir.configuration.parameter import get_parameter_value
from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    OPTIONS_INVOICE_PURPOSE,
)
from tapir.invoice.filters import InvoiceFilter
from tapir.invoice.models import Invoice
from tapir.invoice.serializers import (
    InvoiceCancelRequestSerializer,
    InvoiceReissueResponseSerializer,
    InvoiceSerializer,
)
from tapir.invoice.services.invoice_cancellation_service import (
    InvoiceCannotBeCancelled,
    InvoiceCannotBeDeleted,
    InvoiceCancellationService,
    InvoiceRefundRequiresCreditNote,
)
from tapir.invoice.services.invoice_reissue_service import (
    InvoiceReissueBlocked,
    InvoiceReissueService,
)
from tapir.invoice.services.invoice_download_token_service import (
    build_download_token,
    parse_download_token,
)
from tapir.invoice.services.invoice_mail_sender import InvoiceMailSender
from tapir.invoice.services.invoice_pdf_renderer import InvoicePdfRenderer
from tapir.invoice.services.invoice_reconciliation_service import (
    InvoiceReconciliationService,
)
from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import GrowingPeriod, Member, ProductType
from tapir.wirgarten.parameter_keys import ParameterKeys

PDF_CONTENT_TYPE = "application/pdf"

TRUE_REQUEST_VALUES = {"1", "true", "yes", "y"}


def get_boolean_request_value(request, key: str) -> bool:
    value = request.data.get(key)
    if value is None:
        value = request.query_params.get(key)
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in TRUE_REQUEST_VALUES


class InvoiceFeatureFlagMixin:
    def dispatch(self, request, *args, **kwargs):
        self.cache = {}
        if not self._feature_enabled():
            raise Http404()
        return super().dispatch(request, *args, **kwargs)

    def _feature_enabled(self) -> bool:
        return settings.INVOICE_MODULE_ENABLED and get_parameter_value(
            key=ParameterKeys.INVOICE_ENABLED, cache=self.cache
        )


class InvoiceReconciliationFlagMixin(InvoiceFeatureFlagMixin):
    """The payment reconciliation is optional and off by default outside of tests."""

    def _feature_enabled(self) -> bool:
        return super()._feature_enabled() and get_parameter_value(
            key=ParameterKeys.INVOICE_RECONCILIATION_ENABLED, cache=self.cache
        )


def is_invoice_admin(user) -> bool:
    return user.has_perm(Permission.Payments.VIEW)


def member_may_see_own_invoices(user, cache: dict) -> bool:
    return is_invoice_admin(user) or bool(
        get_parameter_value(key=ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, cache=cache)
    )


class InvoiceListView(InvoiceFeatureFlagMixin, LoginRequiredMixin, TemplateView):
    """The member area page: the member's own invoices with a direct PDF download."""

    template_name = "invoice/invoice_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        member = self.request.user

        if not is_invoice_admin(member) and not get_parameter_value(
            key=ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, cache=self.cache
        ):
            raise PermissionDenied

        context["is_admin"] = is_invoice_admin(member)
        return context


class InvoiceAdminListView(
    InvoiceFeatureFlagMixin, PermissionRequiredMixin, FilterView
):
    """
    The global "Zahlungen / Rechnungen" view, built like the contract list: a filter form, a
    paginated table and a button bar that works on the selected rows.
    """

    permission_required = Permission.Payments.VIEW
    template_name = "invoice/invoice_admin_list.html"
    filterset_class = InvoiceFilter
    # The same page size as the payments list, so both lists page the same way: Django's
    # ``Paginator``, the widget of the shared filter-list template and ``filter_query`` keeping the
    # filters in the page links.
    paginate_by = 50
    model = Invoice
    # "invoices" or "credit_notes": the finance tab behind this URL. It pins the document type so
    # the page shows only that kind of document; the type filter is hidden then.
    preset = None

    def get_filterset_kwargs(self, filterset_class):
        kwargs = super().get_filterset_kwargs(filterset_class)
        if not self.preset:
            return kwargs
        data = kwargs.get("data")
        if data is None:
            data = QueryDict(mutable=True)
        else:
            data = data.copy()
        if not data.get("document_type"):
            data["document_type"] = (
                INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
                if self.preset == "credit_notes"
                else INVOICE_DOCUMENT_TYPE_INVOICE
            )
        kwargs["data"] = data
        return kwargs

    def get_queryset(self):
        return (
            Invoice.objects.annotate(
                invoice_total=Sum(
                    "items__amount_gross",
                    filter=Q(document_type=INVOICE_DOCUMENT_TYPE_INVOICE),
                ),
                credit_note_total=Sum(
                    "items__amount_gross",
                    filter=Q(document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE),
                ),
                item_count=Count("items", distinct=True),
            )
            .select_related("member", "growing_period")
            .prefetch_related("items__payment", "credit_notes")
            .order_by("-period_start", "member__last_name")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["preset"] = self.preset
        # The tab already pins the document type, so the type filter is redundant there.
        context["hide_filter_fields"] = ["document_type"] if self.preset else []
        # The generic filter template renders the status help next to the status filter field; the
        # status column header carries the same explanation as a tooltip.
        context["status_filter_help"] = _(
            "Entwurf – der Beleg ist angelegt, aber noch nicht abgeschlossen. Erstellt – das PDF "
            "ist erzeugt, aber noch nicht versendet. Versendet – die E-Mail an das Mitglied ist "
            "verschickt. Storniert – der Beleg ist storniert; die Storno-Gutschrift dokumentiert "
            "die Korrektur."
        )
        # The contracts column links to the contract list behind the invoice positions.
        context["contracts_column_help"] = _(
            "Zeigt die Verträge hinter den Positionen dieses Belegs: Der Link öffnet die "
            "Vertragsliste gefiltert nach Mitglied, Vertragsperiode und Produkttyp. Positionen "
            "ohne Produktvertrag (z. B. Genossenschaftsanteile, Vereinsbeiträge oder "
            "Gutschriften) haben keinen Link."
        )
        # The heading carries the list explanation instead of the former help modal.
        if self.preset == "credit_notes":
            context["list_help"] = _(
                "Die Liste zeigt die Gutschriften (GU) mit Nummer, Mitglied, Rechnungsdatum, "
                "Versanddatum, Status, Leistungszeitraum, Positionen und Gutschriftsbetrag. Eine "
                "Gutschrift korrigiert eine Rechnung und verweist auf sie; Gutschriften lassen "
                "sich nicht stornieren oder neu erzeugen."
            )
        else:
            context["list_help"] = _(
                "Die Liste zeigt die Rechnungen (RE) mit Nummer, Mitglied, Rechnungsdatum, "
                "Versanddatum, Status, Leistungszeitraum, Positionen und Rechnungsbetrag. Jede "
                "Position verlinkt auf die Zahlungen, aus denen sie entstanden ist. Hier werden "
                "Rechnungen versendet, neu erstellt und storniert. Status: Entwurf = angelegt, "
                "aber nicht abgeschlossen; Erstellt = PDF erzeugt, noch nicht versendet; "
                "Versendet = Mail an das Mitglied ist raus; Storniert = Beleg ist storniert, die "
                "Storno-Gutschrift dokumentiert die Korrektur."
            )
        queryset = self.filterset.qs
        context["invoice_count"] = queryset.count()
        context["invoice_total_sum"] = (
            queryset.aggregate(total=Sum("invoice_total"))["total"] or 0
        )
        context["credit_note_total_sum"] = abs(
            queryset.aggregate(total=Sum("credit_note_total"))["total"] or 0
        )

        query_dict = parse_qs(self.filterset.data.urlencode())
        query_dict.pop("page", None)
        context["filter_query"] = urlencode(query_dict, doseq=True)

        product_type_ids_by_name = self._get_product_type_ids_by_name(
            object_list=context["object_list"]
        )
        context["invoice_rows"] = [
            self._build_row(
                invoice=invoice, product_type_ids_by_name=product_type_ids_by_name
            )
            for invoice in context["object_list"]
        ]
        return context

    @classmethod
    def _build_row(cls, invoice: Invoice, product_type_ids_by_name: dict) -> dict:
        items = list(invoice.items.all())
        is_credit_note = invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        return {
            "invoice": invoice,
            "is_credit_note": is_credit_note,
            "deletable": InvoiceCancellationService.can_delete(invoice),
            "cancellable": (
                InvoiceCancellationService.get_cancellation_block_reason(invoice)
                is None
            ),
            "reissuable": InvoiceReissueService.get_block_reason(invoice) is None,
            "has_credit_note": bool(invoice.credit_notes.all()),
            "invoice_amount": (
                None if is_credit_note else invoice.invoice_total or Decimal(0)
            ),
            "credit_note_amount": (
                abs(invoice.credit_note_total or Decimal(0)) if is_credit_note else None
            ),
            "items": [
                {
                    "description": item.description,
                    "quantity": item.quantity,
                    "unit_price_gross": cls._get_unit_price_gross(item=item),
                    "payments_url": cls._build_payments_url(invoice=invoice, item=item),
                }
                for item in items
            ],
            "contract_links": cls._build_contract_links(
                invoice=invoice,
                items=items,
                product_type_ids_by_name=product_type_ids_by_name,
            ),
        }

    @staticmethod
    def _get_unit_price_gross(item) -> Decimal:
        if not item.quantity:
            return Decimal(0)
        return (item.unit_price_net * (1 + item.tax_rate / 100)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    @staticmethod
    def _get_product_type_ids_by_name(object_list) -> dict:
        """
        A position carries the payment type, which is the product type name for product contracts.

        Resolved once per page instead of once per position, and only for the types that actually
        appear.
        """
        payment_types = {
            item.payment.type
            for invoice in object_list
            for item in invoice.items.all()
            if item.payment is not None
        }
        if not payment_types:
            return {}
        return {
            product_type.name: product_type.id
            for product_type in ProductType.objects.filter(name__in=payment_types)
        }

    @classmethod
    def _build_contract_links(
        cls, invoice: Invoice, items: list, product_type_ids_by_name: dict
    ) -> list[dict]:
        """
        The links to the contract list of that member, filtered by member and period.

        One link per billed product type: a product contract carries the product type name as its
        payment type, and the variant is not part of the invoice snapshot - so the link shows every
        variant of that product type instead of guessing one. An invoice without a resolvable
        product type (coop shares, credits, a deleted payment) still links to the member's contracts
        of that period.
        """
        links: dict[str, str | None] = {}
        for item in items:
            payment_type = item.payment.type if item.payment is not None else None
            product_type_id = product_type_ids_by_name.get(payment_type, "")
            links.setdefault(
                cls._build_contract_url(
                    invoice=invoice, product_type_id=product_type_id
                ),
                payment_type if product_type_id else None,
            )
        if not links:
            links[cls._build_contract_url(invoice=invoice, product_type_id="")] = None
        return [{"label": label, "url": url} for url, label in links.items()]

    @staticmethod
    def _build_contract_url(invoice: Invoice, product_type_id: str) -> str:
        parameters = {
            "member": invoice.member_id,
            "period": invoice.growing_period_id or "",
            "product__type": product_type_id,
            "o": "",
        }
        return f"{reverse('wirgarten:subscription_list')}?{urlencode(parameters)}"

    @staticmethod
    def _build_payments_url(invoice: Invoice, item) -> str:
        """The payments behind this position, filtered by member, period, month and payment type.

        The invoice is only a snapshot of the payments: the payments list is where an administrator
        sees what the position is made of and which export it ended up in.
        """
        parameters = {
            "member": invoice.member_id,
            "period": invoice.growing_period_id or "",
            # The payments list filters by the month of the due date, so the position shows only
            # the payments of the invoice's month.
            "month": invoice.period_start.month,
            "type": item.payment.type if item.payment is not None else "",
        }
        return f"{reverse('payments:payment_list')}?{urlencode(parameters)}"


class InvoiceReconciliationView(
    InvoiceReconciliationFlagMixin,
    PermissionRequiredMixin,
    TemplateView,
):
    """Reconciliation table: invoices, credit notes and payments per member.

    One row per member, with the difference between the invoiced amount (invoices plus credit
    notes) and the debited amount (direct debits minus credit payouts). A difference is a candidate
    for an error in the data or in the builders; ``InvoiceReconciliationService`` documents the
    rule and its known, intentional exceptions.
    """

    permission_required = Permission.Payments.VIEW
    template_name = "invoice/invoice_reconciliation.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        growing_period = self._get_growing_period()
        only_mismatches = self.request.GET.get("only_mismatches") == "1"

        rows = InvoiceReconciliationService.build_rows(
            growing_period=growing_period,
            only_mismatches=only_mismatches,
            cache=self.cache,
        )
        context["rows"] = rows
        context["mismatch_count"] = sum(1 for row in rows if row["is_mismatch"])
        context["totals"] = self._build_totals(rows=rows)
        context["growing_periods"] = GrowingPeriod.objects.order_by("-start_date")
        context["selected_period_id"] = (
            growing_period.id if growing_period is not None else ""
        )
        context["only_mismatches"] = only_mismatches
        return context

    def _get_growing_period(self) -> GrowingPeriod | None:
        period_id = self.request.GET.get("period")
        if not period_id:
            return None
        return get_object_or_404(GrowingPeriod, id=period_id)

    @staticmethod
    def _build_totals(rows: list[dict]) -> dict:
        def total_of(key: str) -> Decimal:
            return sum((row[key] for row in rows), Decimal(0)).quantize(Decimal("0.01"))

        return {
            "invoices_total": total_of("invoices_total"),
            "credit_notes_total": total_of("credit_notes_total"),
            "debits_total": total_of("debits_total"),
            "payouts_total": total_of("payouts_total"),
            "credits_total": total_of("credits_total"),
            "difference": total_of("difference"),
        }


class InvoiceDownloadView(InvoiceFeatureFlagMixin, LoginRequiredMixin, View):
    """Download through the logged in user: own invoice, or any invoice for payments.view."""

    def get(self, request, invoice_id):
        invoice = get_object_or_404(Invoice, id=invoice_id)

        if invoice.member_id != request.user.pk and not is_invoice_admin(request.user):
            raise PermissionDenied
        if not member_may_see_own_invoices(request.user, cache=self.cache):
            raise PermissionDenied

        return build_pdf_response(invoice=invoice, cache=self.cache)


class InvoiceTokenDownloadView(InvoiceFeatureFlagMixin, View):
    """Download through the link from the mail: no login, signed token, 30 days."""

    def get(self, request, token):
        try:
            invoice = parse_download_token(token=token)
        except Http404 as error:
            # An expired link delivers no PDF, only a hint towards the member area.
            return TemplateResponse(
                request,
                "invoice/token_invalid.html",
                {"reason": str(error)},
                status=404,
            )
        return build_pdf_response(invoice=invoice, cache=self.cache)


class InvoicePreviewView(InvoiceFeatureFlagMixin, LoginRequiredMixin, View):
    """Inline preview: the invoice's member and the invoice admins, so a click opens the PDF."""

    def get(self, request, invoice_id):
        invoice = get_object_or_404(Invoice, id=invoice_id)
        if invoice.member_id != request.user.pk and not is_invoice_admin(request.user):
            raise PermissionDenied
        if not member_may_see_own_invoices(request.user, cache=self.cache):
            raise PermissionDenied
        return build_pdf_response(
            invoice=invoice, cache=self.cache, as_attachment=False
        )


class InvoicePotentialPreviewView(InvoiceFeatureFlagMixin, LoginRequiredMixin, View):
    """Inline preview of an invoice that does not exist yet.

    The member page links the invoices that are still to come here: their period has no stored
    invoice (and no stored payments), so the preview is built from the payments
    ``MonthPaymentBuilder`` estimates and rendered with a "VORSCHAU" mark. Nothing is stored.
    """

    def get(self, request, member_id, purpose, period_start):
        member = get_object_or_404(Member, id=member_id)
        if member.pk != request.user.pk and not is_invoice_admin(request.user):
            raise PermissionDenied
        if not member_may_see_own_invoices(request.user, cache=self.cache):
            raise PermissionDenied
        if purpose not in dict(OPTIONS_INVOICE_PURPOSE):
            raise Http404("Unknown invoice purpose.")
        try:
            period_start_date = datetime.date.fromisoformat(period_start)
        except ValueError as error:
            raise Http404("The period start is not a date.") from error

        invoice, items = MemberInvoiceOverviewService.build_preview_invoice(
            member=member,
            purpose=purpose,
            period_start=period_start_date,
            cache=self.cache,
        )
        if invoice is None:
            raise Http404(
                "There is no invoice to preview for this member, purpose and period."
            )

        pdf_bytes = InvoicePdfRenderer.render_preview_pdf(
            invoice=invoice, items=items, cache=self.cache
        )
        response = HttpResponse(pdf_bytes, content_type=PDF_CONTENT_TYPE)
        response["Content-Disposition"] = 'inline; filename="Vorschau-Rechnung.pdf"'
        return response


class InvoiceListApiView(InvoiceFeatureFlagMixin, APIView):
    """The list the frontend table uses; the member only ever sees their own invoices."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: InvoiceSerializer(many=True)})
    def get(self, request):
        member = request.user
        if not is_invoice_admin(member) and not get_parameter_value(
            key=ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, cache=self.cache
        ):
            raise PermissionDenied

        invoices = (
            Invoice.objects.filter(member=member)
            .prefetch_related("items")
            .order_by("-period_start")
        )
        return Response(InvoiceSerializer(invoices, many=True).data)


class InvoiceRecreateView(InvoiceFeatureFlagMixin, APIView):
    """Admin "neu erstellen": re-render with the current data, the number stays the same."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: InvoiceSerializer})
    def post(self, request, invoice_id):
        if not request.user.has_perm(Permission.Payments.MANAGE):
            raise PermissionDenied

        invoice = get_object_or_404(Invoice, id=invoice_id)
        InvoicePdfRenderer.render_invoice(invoice=invoice, cache=self.cache)
        return Response(InvoiceSerializer(invoice).data)


class InvoiceDeleteView(InvoiceFeatureFlagMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        responses={
            204: None,
            409: OpenApiResponse(
                description="The document is sent, has a credit note, is a cancellation credit note or contains exported payments; cancel it instead."
            ),
        }
    )
    def delete(self, request, invoice_id):
        if not request.user.has_perm(Permission.Payments.MANAGE):
            raise PermissionDenied

        invoice = get_object_or_404(Invoice, id=invoice_id)
        try:
            InvoiceCancellationService.delete(invoice=invoice, cache=self.cache)
        except InvoiceCannotBeDeleted as error:
            return Response({"code": error.code}, status=status.HTTP_409_CONFLICT)
        return Response(status=204)

    def post(self, request, invoice_id):
        """The server rendered admin table posts a form, the frontend uses DELETE."""
        return self.delete(request, invoice_id)


class InvoiceCancelView(InvoiceFeatureFlagMixin, APIView):
    """Cancels a regular invoice, optionally with the credit note that corrects it."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        request=InvoiceCancelRequestSerializer,
        responses={
            200: InvoiceSerializer,
            409: OpenApiResponse(
                description="The document is a credit note, already cancelled, already has a credit note, shares a payment or needs a credit note for its refund."
            ),
        },
    )
    def post(self, request, invoice_id):
        if not request.user.has_perm(Permission.Payments.MANAGE):
            raise PermissionDenied

        invoice = get_object_or_404(Invoice, id=invoice_id)
        block_reason = InvoiceCancellationService.get_cancellation_block_reason(invoice)
        if block_reason is not None:
            return Response({"code": block_reason}, status=status.HTTP_409_CONFLICT)

        try:
            InvoiceCancellationService.cancel(
                invoice=invoice,
                create_credit_note=get_boolean_request_value(
                    request=request, key="create_credit_note"
                ),
                cache=self.cache,
                actor=request.user,
            )
        except InvoiceRefundRequiresCreditNote:
            return Response(
                {"code": InvoiceRefundRequiresCreditNote.code},
                status=status.HTTP_409_CONFLICT,
            )
        except InvoiceCannotBeCancelled as error:
            return Response({"code": error.code}, status=status.HTTP_409_CONFLICT)
        return Response(InvoiceSerializer(invoice).data)


class InvoiceReissueView(InvoiceFeatureFlagMixin, APIView):
    """Admin "stornieren und neu erzeugen": rebuild the selected document."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        request=InvoiceCancelRequestSerializer,
        responses={
            200: InvoiceReissueResponseSerializer,
            409: OpenApiResponse(
                description="The document cannot be reissued; the code names the reason."
            ),
        },
    )
    def post(self, request, invoice_id):
        if not request.user.has_perm(Permission.Payments.MANAGE):
            raise PermissionDenied

        invoice = get_object_or_404(Invoice, id=invoice_id)
        block_reason = InvoiceReissueService.get_block_reason(invoice)
        if block_reason is not None:
            return Response({"code": block_reason}, status=status.HTTP_409_CONFLICT)

        try:
            cancelled, replacement = InvoiceReissueService.reissue(
                invoice=invoice,
                create_credit_note=get_boolean_request_value(
                    request=request, key="create_credit_note"
                ),
                cache=self.cache,
                actor=request.user,
            )
        except InvoiceReissueBlocked as error:
            return Response({"code": error.code}, status=status.HTTP_409_CONFLICT)

        return Response(
            {
                "cancelled": (
                    InvoiceSerializer(cancelled).data if cancelled is not None else None
                ),
                "replacement": InvoiceSerializer(replacement).data,
            }
        )


class InvoiceSendView(InvoiceFeatureFlagMixin, APIView):
    """Admin "per E-Mail senden": send the invoice mail for one invoice.

    The server-rendered form POSTs here; the response is JSON. The button in the list stays disabled
    for documents outside the retry window.
    """

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        responses={
            200: InvoiceSerializer,
            400: OpenApiResponse(
                description="The document date is outside the retry window."
            ),
        },
    )
    def post(self, request, invoice_id):
        if not request.user.has_perm(Permission.Payments.MANAGE):
            raise PermissionDenied

        invoice = get_object_or_404(Invoice, id=invoice_id)
        sent = InvoiceMailSender.send_invoice_mail(invoice=invoice, cache=self.cache)
        if not sent:
            return Response(
                {
                    "error": "Dokumente, deren Rechnungsdatum länger als 7 Tage zurückliegt, werden nicht per E-Mail versendet."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(InvoiceSerializer(invoice).data)


class InvoiceMonthZipView(InvoiceFeatureFlagMixin, PermissionRequiredMixin, View):
    """Batch download: the filtered invoices in a single ZIP."""

    permission_required = Permission.Payments.VIEW

    def get(self, request):
        invoices = InvoiceFilter(request.GET, queryset=Invoice.objects.all()).qs

        buffer = io.BytesIO()
        with zipfile.ZipFile(
            buffer, mode="w", compression=zipfile.ZIP_DEFLATED
        ) as archive:
            for invoice in invoices.select_related("pdf_file", "zugferd_file"):
                file = invoice.zugferd_file or invoice.pdf_file
                if file is None:
                    continue
                archive.writestr(
                    f"Rechnung-{invoice.number or invoice.id}.pdf",
                    bytes(file.file),
                )

        return FileResponse(
            io.BytesIO(buffer.getvalue()),
            as_attachment=True,
            filename="Rechnungen.zip",
            content_type="application/zip",
        )


class InvoiceCsvExportView(InvoiceFeatureFlagMixin, PermissionRequiredMixin, View):
    """CSV for accounting; the column set is still to be agreed with the tax office."""

    permission_required = Permission.Payments.VIEW

    def get(self, request):
        invoices = (
            InvoiceFilter(request.GET, queryset=Invoice.objects.all())
            .qs.prefetch_related("items")
            .select_related("member")
        )

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="Rechnungen.csv"'

        writer = csv.writer(response, delimiter=";")
        writer.writerow(
            [
                "Rechnungsnummer",
                "Rechnungsdatum",
                "Leistungszeitraum von",
                "Leistungszeitraum bis",
                "Mitgliedsnummer",
                "Anlass",
                "Netto",
                "Brutto",
            ]
        )
        for invoice in invoices:
            net = sum(item.amount_net for item in invoice.items.all())
            gross = sum(item.amount_gross for item in invoice.items.all())
            writer.writerow(
                [
                    invoice.number or "",
                    invoice.invoice_date,
                    invoice.period_start,
                    invoice.period_end,
                    invoice.member.member_no or "",
                    invoice.purpose,
                    net,
                    gross,
                ]
            )
        return response


def build_pdf_response(
    invoice: Invoice, cache: dict, as_attachment: bool = True
) -> FileResponse:
    if invoice.zugferd_file is None and invoice.pdf_file is None:
        # The invoice is the source of truth and its file is derived from it: render it on first
        # access instead of answering 404 for an invoice that has not been rendered yet.
        InvoicePdfRenderer.render_invoice(invoice=invoice, cache=cache)
        invoice.refresh_from_db()
    # Every download path delivers the ZUGFeRD file when one was created: it is the same visible
    # PDF with the machine readable e-invoice part attached. When the mandatory settings for the
    # e-invoice are missing, only the plain PDF exists and that is what gets delivered.
    file = invoice.zugferd_file or invoice.pdf_file
    if file is None:
        raise Http404("The invoice has no PDF yet.")
    return FileResponse(
        io.BytesIO(bytes(file.file)),
        as_attachment=as_attachment,
        filename=f"Rechnung-{invoice.number or invoice.id}.pdf",
        content_type=PDF_CONTENT_TYPE,
    )
