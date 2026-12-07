from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import HttpRequest, HttpResponse
from django.views import View
from django.views.generic import TemplateView
from drf_spectacular.utils import extend_schema
from rest_framework import parsers, permissions
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from tapir.generic_exports.permissions import HasCoopManagePermission
from tapir.utils.exceptions import TapirDataImportException
from tapir.utils.serializers_member_import import (
    MemberImportResultSerializer,
    MemberImportUploadSerializer,
)
from tapir.utils.services.member_csv_upload_service import MemberCsvUploadService
from tapir.wirgarten.constants import Permission


class MemberImportView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    permission_required = Permission.Coop.MANAGE
    template_name = "utils/member_import.html"
    extra_context = {"page_title": "Mitglieder importieren"}


class MemberImportPreviewView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]
    parser_classes = [parsers.MultiPartParser]

    @extend_schema(
        request=MemberImportUploadSerializer,
        responses={200: MemberImportResultSerializer},
        operation_id="member_import_preview",
    )
    def post(self, request: Request) -> Response:
        serializer = MemberImportUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = MemberCsvUploadService.run(
                file=serializer.validated_data["file"], dry_run=True, actor=request.user
            )
        except TapirDataImportException as error:
            raise ValidationError({"detail": str(error)}) from error
        return Response(MemberImportResultSerializer(result).data)


class MemberImportApplyView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]
    parser_classes = [parsers.MultiPartParser]

    @extend_schema(
        request=MemberImportUploadSerializer,
        responses={200: MemberImportResultSerializer},
        operation_id="member_import_apply",
    )
    def post(self, request: Request) -> Response:
        serializer = MemberImportUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = MemberCsvUploadService.run(
                file=serializer.validated_data["file"],
                dry_run=False,
                actor=request.user,
            )
        except TapirDataImportException as error:
            raise ValidationError({"detail": str(error)}) from error
        return Response(MemberImportResultSerializer(result).data)


class MemberImportTemplateView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = Permission.Coop.MANAGE

    def get(self, request: HttpRequest) -> HttpResponse:
        response = HttpResponse(
            MemberCsvUploadService.build_template(),
            content_type="text/csv; charset=utf-8",
        )
        response["Content-Disposition"] = (
            'attachment; filename="Mitglieder-Vorlage.csv"'
        )
        return response
