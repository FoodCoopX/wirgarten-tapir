"""Member and admin access to invoices.

Two access paths:

* the member area and the admin pages authorise through the **logged in user** (no token at all),
* the link from the mail carries a **signed token** and needs no login; it is valid for 30 days and
  is bound to exactly one invoice (see ``services/invoice_download_token_service``).

The whole app sits behind the ``INVOICE_ENABLED`` feature flag: while it is off, every page and
every endpoint answers 404, so an installation that does not invoice exposes nothing.

The pages are server rendered (they work without JavaScript); the interactive table is rendered by
a React island that calls the same API.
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
from django.template.response import TemplateResponse
from django.views.generic import TemplateView, View
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from tapir.configuration.parameter import get_parameter_value
from tapir.invoice.config import INVOICE_MAIL_RETRY_WINDOW_DAYS, OPTIONS_INVOICE_PURPOSE
from tapir.invoice.models import Invoice
from tapir.invoice.serializers import (
    InvoiceCancelRequestSerializer,
    InvoiceSerializer,
)
from tapir.invoice.services.invoice_deletion_service import InvoiceDeletionService
from tapir.invoice.services.invoice_cancellation_service import (
    InvoiceCancellationService,
)
from tapir.invoice.services.invoice_download_token_service import (
    build_download_token,
    parse_download_token,
)
from tapir.invoice.services.invoice_mail_sender import InvoiceMailSender
from tapir.invoice.services.invoice_pdf_renderer import InvoicePdfRenderer
from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import Member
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
        if not settings.INVOICE_MODULE_ENABLED or not get_parameter_value(
            key=ParameterKeys.INVOICE_ENABLED, cache=self.cache
        ):
            raise Http404()
        return super().dispatch(request, *args, **kwargs)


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

        context["invoices"] = (
            Invoice.objects.filter(member=member)
            .annotate(total_gross=Sum("items__amount_gross"))
            .order_by("-period_start", "purpose")
        )
        context["is_admin"] = is_invoice_admin(member)
        return context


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
        context["mail_retry_window_days"] = INVOICE_MAIL_RETRY_WINDOW_DAYS
        return context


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
