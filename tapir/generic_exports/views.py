import datetime

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.generic import TemplateView
from drf_spectacular.utils import extend_schema, OpenApiParameter
from rest_framework import status, viewsets, permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from weasyprint.urls import FatalURLFetchingError

from tapir.accounts.services.email_normaliser import EmailNormaliser
from tapir.generic_exports.exceptions import TemplateAlreadyExistsException
from tapir.generic_exports.models import CsvExport, PdfExport
from tapir.generic_exports.permissions import HasCoopManagePermission
from tapir.generic_exports.serializers import (
    ExportSegmentSerializer,
    CsvExportModelSerializer,
    BuildCsvExportResponseSerializer,
    PdfExportModelSerializer,
    PdfExportTemplateSerializer,
)
from tapir.generic_exports.services.csv_export_builder import CsvExportBuilder
from tapir.generic_exports.services.csv_export_template_manager import (
    CsvExportTemplateManager,
)
from tapir.generic_exports.services.export_segment_manager import ExportSegmentManager
from tapir.generic_exports.services.pdf_export_builder import PdfExportBuilder
from tapir.generic_exports.services.pdf_export_template_manager import (
    PdfExportTemplateManager,
)
from tapir.subscriptions.serializers import OrderConfirmationResponseSerializer
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.utils import legal_status_is_cooperative


def normalised_email_recipients(
    serializer: CsvExportModelSerializer | PdfExportModelSerializer,
) -> dict:
    if "email_recipients" not in serializer.validated_data:
        return {}
    return {
        "email_recipients": [
            EmailNormaliser.normalise(address)
            for address in serializer.validated_data["email_recipients"]
        ]
    }


class CsvExportEditorView(PermissionRequiredMixin, TemplateView):
    permission_required = Permission.Coop.MANAGE
    template_name = "generic_exports/csv_export_editor.html"


class GetExportSegmentsView(APIView):
    @extend_schema(
        responses={200: ExportSegmentSerializer(many=True)},
    )
    def get(self, request):
        if not request.user.has_perm(Permission.Coop.MANAGE):
            return Response(status=status.HTTP_403_FORBIDDEN)

        cache = {}
        show_cooperative_segments = legal_status_is_cooperative(cache=cache)
        saved_segment_ids = set()
        if not show_cooperative_segments:
            # Keep the data source available when editing an existing export.
            saved_segment_ids.update(
                CsvExport.objects.values_list("export_segment_id", flat=True)
            )
            saved_segment_ids.update(
                PdfExport.objects.values_list("export_segment_id", flat=True)
            )

        segment_datas = []
        for segment in ExportSegmentManager.registered_export_segments.values():
            if segment.is_available is not None and not segment.is_available(cache):
                continue
            if (
                segment.cooperative_only
                and not show_cooperative_segments
                and segment.id not in saved_segment_ids
            ):
                continue
            segment_datas.append(
                {
                    "id": segment.id,
                    "display_name": segment.display_name,
                    "description": (
                        segment.get_description(cache)
                        if segment.get_description is not None
                        else segment.description
                    ),
                    "columns": [
                        {
                            "id": column.id,
                            "display_name": column.display_name,
                            "description": column.description,
                        }
                        for column in segment.get_available_columns()
                    ],
                }
            )
        segment_datas.sort(key=lambda x: x["display_name"])

        return Response(
            ExportSegmentSerializer(segment_datas, many=True).data,
            status=status.HTTP_200_OK,
        )


class CsvExportViewSet(viewsets.ModelViewSet):
    queryset = CsvExport.objects.all().order_by("name")
    serializer_class = CsvExportModelSerializer
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    def perform_create(self, serializer: CsvExportModelSerializer):
        serializer.save(**normalised_email_recipients(serializer))

    def perform_update(self, serializer: CsvExportModelSerializer):
        serializer.save(**normalised_email_recipients(serializer))


class BuildCsvExportView(APIView):
    @extend_schema(
        responses={200: BuildCsvExportResponseSerializer()},
        parameters=[
            OpenApiParameter(name="csv_export_id", type=str),
            OpenApiParameter(name="reference_datetime", type=datetime.datetime),
        ],
    )
    def get(self, request):
        if not request.user.has_perm(Permission.Coop.MANAGE):
            return Response(status=status.HTTP_403_FORBIDDEN)

        csv_export = get_object_or_404(
            CsvExport, id=request.query_params.get("csv_export_id")
        )
        reference_datetime = datetime.datetime.fromisoformat(
            request.query_params.get("reference_datetime")
        )

        exported_file = CsvExportBuilder.create_exported_file(
            csv_export, reference_datetime
        )

        return Response(
            BuildCsvExportResponseSerializer(
                {
                    "file_name": exported_file.name,
                    "file_as_string": exported_file.file.decode("utf-8"),
                }
            ).data,
            status=status.HTTP_200_OK,
        )


class PdfExportEditorView(PermissionRequiredMixin, TemplateView):
    permission_required = Permission.Coop.MANAGE
    template_name = "generic_exports/pdf_export_editor.html"


class PdfExportViewSet(viewsets.ModelViewSet):
    queryset = PdfExport.objects.all().order_by("name")
    serializer_class = PdfExportModelSerializer
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    def perform_create(self, serializer: PdfExportModelSerializer):
        serializer.save(**normalised_email_recipients(serializer))

    def perform_update(self, serializer: PdfExportModelSerializer):
        serializer.save(**normalised_email_recipients(serializer))


class BuildPdfExportView(APIView):
    @extend_schema(
        responses={200: str},
        parameters=[
            OpenApiParameter(name="pdf_export_id", type=str),
            OpenApiParameter(name="reference_datetime", type=datetime.datetime),
        ],
    )
    def get(self, request):
        if not request.user.has_perm(Permission.Coop.MANAGE):
            return Response(status=status.HTTP_403_FORBIDDEN)

        pdf_export = get_object_or_404(
            PdfExport, id=request.query_params.get("pdf_export_id")
        )
        reference_datetime = datetime.datetime.fromisoformat(
            request.query_params.get("reference_datetime")
        )

        try:
            exported_files = PdfExportBuilder.create_exported_files(
                pdf_export, reference_datetime
            )
        except FatalURLFetchingError as error:
            raise ValidationError(error)

        return Response(
            reverse("wirgarten:exported_files_download", args=[exported_files[0].id]),
            status=status.HTTP_200_OK,
        )


class PdfExportTemplateListApiView(APIView):
    @extend_schema(
        responses={200: PdfExportTemplateSerializer(many=True)},
    )
    def get(self, request):
        if not request.user.has_perm(Permission.Coop.MANAGE):
            return Response(status=status.HTTP_403_FORBIDDEN)
        cache = {}
        return Response(
            PdfExportTemplateSerializer(
                PdfExportTemplateManager.get_templates(cache=cache).values(), many=True
            ).data,
            status=status.HTTP_200_OK,
        )


class CreatePdfExportFromTemplateApiView(APIView):
    @extend_schema(
        responses={200: OrderConfirmationResponseSerializer},
        parameters=[OpenApiParameter(name="template_id", type=str)],
    )
    def post(self, request):
        if not request.user.has_perm(Permission.Coop.MANAGE):
            return Response(status=status.HTTP_403_FORBIDDEN)

        cache = {}

        try:
            with transaction.atomic():
                PdfExportTemplateManager.create_exports_from_template(
                    request.query_params.get("template_id"), cache=cache
                )
        except TemplateAlreadyExistsException as error:
            return Response(
                OrderConfirmationResponseSerializer(
                    {"order_confirmed": False, "error": str(error)}
                ).data,
                status=status.HTTP_200_OK,
            )

        return Response(
            OrderConfirmationResponseSerializer({"order_confirmed": True}).data,
            status=status.HTTP_200_OK,
        )


class CsvExportTemplateListApiView(APIView):
    @extend_schema(
        responses={200: PdfExportTemplateSerializer(many=True)},
    )
    def get(self, request):
        if not request.user.has_perm(Permission.Coop.MANAGE):
            return Response(status=status.HTTP_403_FORBIDDEN)

        return Response(
            PdfExportTemplateSerializer(
                CsvExportTemplateManager.get_templates(cache={}).values(), many=True
            ).data,
            status=status.HTTP_200_OK,
        )


class CreateCsvExportFromTemplateApiView(APIView):
    @extend_schema(
        responses={200: OrderConfirmationResponseSerializer},
        parameters=[OpenApiParameter(name="template_id", type=str)],
    )
    def post(self, request):
        if not request.user.has_perm(Permission.Coop.MANAGE):
            return Response(status=status.HTTP_403_FORBIDDEN)

        try:
            with transaction.atomic():
                CsvExportTemplateManager.create_exports_from_template(
                    template_id=request.query_params.get("template_id"), cache={}
                )
        except TemplateAlreadyExistsException as error:
            return Response(
                OrderConfirmationResponseSerializer(
                    {"order_confirmed": False, "error": str(error)}
                ).data,
                status=status.HTTP_200_OK,
            )

        return Response(
            OrderConfirmationResponseSerializer({"order_confirmed": True}).data,
            status=status.HTTP_200_OK,
        )
