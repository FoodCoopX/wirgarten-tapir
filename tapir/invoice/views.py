"""Admin access to invoices.

The admin pages authorise through the logged-in user and the payments permissions. The whole app
sits behind the ``INVOICE_ENABLED`` feature flag: while it is off, every page and endpoint answers
404.
"""

import csv
import datetime
import io
import zipfile
from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.db.models import Sum
from django.views.generic import TemplateView, View
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from tapir.configuration.parameter import get_parameter_value
from tapir.invoice.models import Invoice
from tapir.invoice.serializers import (
    InvoiceCancelRequestSerializer,
    InvoiceSerializer,
)
from tapir.invoice.services.invoice_deletion_service import InvoiceDeletionService
from tapir.invoice.services.invoice_cancellation_service import (
    InvoiceCancellationService,
)
from tapir.invoice.services.invoice_pdf_renderer import InvoicePdfRenderer
from tapir.wirgarten.constants import Permission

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
    """While the feature flag is off, the invoice pages and endpoints do not exist."""

    def dispatch(self, request, *args, **kwargs):
        self.cache = {}
        if not settings.INVOICE_MODULE_ENABLED or not get_parameter_value(
            key=ParameterKeys.INVOICE_ENABLED, cache=self.cache
        ):
            raise Http404()
        return super().dispatch(request, *args, **kwargs)


def is_invoice_admin(user) -> bool:
    return user.has_perm(Permission.Payments.VIEW)


class InvoiceAdminListView(
    InvoiceFeatureFlagMixin, PermissionRequiredMixin, TemplateView
):
    """The global "Zahlungen / Rechnungen" view: every invoice of the selected month."""

    permission_required = Permission.Payments.VIEW
    template_name = "invoice/invoice_admin_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invoices = (
            Invoice.objects.annotate(total_gross=Sum("items__amount_gross"))
            .select_related("member")
            .order_by("-period_start", "member__last_name")
        )

        month_filter = self.request.GET.get("month_filter")
        year_filter = self.request.GET.get("year_filter")
        if month_filter and int(month_filter) > 0:
            invoices = invoices.filter(period_start__month=int(month_filter))
        if year_filter:
            invoices = invoices.filter(period_start__year=int(year_filter))

        context["invoices"] = invoices
        context["month_filter"] = month_filter or ""
        context["year_filter"] = year_filter or ""
        context["month_options"] = [(str(month), month) for month in range(1, 13)]
        context["year_options"] = list(range(2020, datetime.date.today().year + 2))
        return context


class InvoiceDownloadView(InvoiceFeatureFlagMixin, LoginRequiredMixin, View):
    """Download through the logged in user: own invoice, or any invoice for payments.view."""

    def get(self, request, invoice_id):
        invoice = get_object_or_404(Invoice, id=invoice_id)

        if not (is_invoice_admin(request.user) or invoice.member_id == request.user.pk):
            raise PermissionDenied

        return build_pdf_response(invoice=invoice)


class InvoicePreviewView(InvoiceFeatureFlagMixin, LoginRequiredMixin, View):
    """Inline preview: the invoice's member and the invoice admins, so a click opens the PDF."""

    def get(self, request, invoice_id):
        invoice = get_object_or_404(Invoice, id=invoice_id)
        if not (is_invoice_admin(request.user) or invoice.member_id == request.user.pk):
            raise PermissionDenied
        return build_pdf_response(invoice=invoice, as_attachment=False)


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
                description="The document is sent or has a credit note; cancel it instead."
            ),
        }
    )
    def delete(self, request, invoice_id):
        if not request.user.has_perm(Permission.Payments.MANAGE):
            raise PermissionDenied

        invoice = get_object_or_404(Invoice, id=invoice_id)
        block_reason = InvoiceCancellationService.get_deletion_block_reason(invoice)
        if block_reason is not None:
            return Response({"code": block_reason}, status=status.HTTP_409_CONFLICT)

        InvoiceDeletionService.delete_invoice(invoice=invoice, actor=request.user)
        return Response(status=204)

    def post(self, request, invoice_id):
        """The server rendered admin table posts a form, the frontend uses DELETE."""
        return self.delete(request, invoice_id)


class InvoiceCancelView(InvoiceFeatureFlagMixin, APIView):
    """Cancels a document, optionally with the credit note that corrects it."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        request=InvoiceCancelRequestSerializer,
        responses={200: InvoiceSerializer},
    )
    def post(self, request, invoice_id):
        if not request.user.has_perm(Permission.Payments.MANAGE):
            raise PermissionDenied

        invoice = get_object_or_404(Invoice, id=invoice_id)
        InvoiceCancellationService.cancel(
            invoice=invoice,
            create_credit_note=get_boolean_request_value(
                request=request, key="create_credit_note"
            ),
            cache=self.cache,
            actor=request.user,
        )
        return Response(InvoiceSerializer(invoice).data)


class InvoiceMonthZipView(InvoiceFeatureFlagMixin, PermissionRequiredMixin, View):
    """Batch download: all invoices of one month in a single ZIP."""

    permission_required = Permission.Payments.VIEW

    def get(self, request):
        month = int(request.GET.get("month_filter") or datetime.date.today().month)
        year = int(request.GET.get("year_filter") or datetime.date.today().year)

        invoices = Invoice.objects.filter(
            period_start__month=month, period_start__year=year
        ).select_related("pdf_file", "zugferd_file")

        buffer = io.BytesIO()
        with zipfile.ZipFile(
            buffer, mode="w", compression=zipfile.ZIP_DEFLATED
        ) as archive:
            for invoice in invoices:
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
            filename=f"Rechnungen-{year}-{month:02d}.zip",
            content_type="application/zip",
        )


class InvoiceCsvExportView(InvoiceFeatureFlagMixin, PermissionRequiredMixin, View):
    """CSV for accounting; the column set is still to be agreed with the tax office."""

    permission_required = Permission.Payments.VIEW

    def get(self, request):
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
        for invoice in Invoice.objects.prefetch_related("items").select_related(
            "member"
        ):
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


def build_pdf_response(invoice: Invoice, as_attachment: bool = True) -> FileResponse:
    # Every download path delivers the ZUGFeRD file when one was created: it is the same visible
    # PDF with the machine readable e-invoice part attached. Only when no ZUGFeRD file exists -
    # mandatory settings missing, or the "minimal" kind - the plain PDF is delivered.
    file = invoice.zugferd_file or invoice.pdf_file
    if file is None:
        raise Http404("The invoice has no PDF yet.")
    return FileResponse(
        io.BytesIO(bytes(file.file)),
        as_attachment=as_attachment,
        filename=f"Rechnung-{invoice.number or invoice.id}.pdf",
        content_type=PDF_CONTENT_TYPE,
    )
