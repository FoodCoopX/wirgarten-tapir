import csv
import io
import uuid
from dataclasses import dataclass, field

from django.core.cache import cache as upload_cache
from django.core.files.uploadedfile import UploadedFile
from django.core.management.base import OutputWrapper
from django.db import transaction

from tapir.log.models import LogEntry
from tapir.utils.config import (
    MEMBER_IMPORT_STATUS_CREATED,
    MEMBER_IMPORT_STATUS_SKIPPED,
)
from tapir.utils.exceptions import TapirDataImportException
from tapir.utils.services.member_importer import MemberImporter
from tapir.utils.services.member_import_column import MemberImportColumn
from tapir.utils.services.data_import_utils import DataImportUtils
from tapir.utils.services.csv_file_reader import CsvData, CsvFileReader
from tapir.wirgarten.models import Member


@dataclass
class MemberImportRowResult:
    line: int
    status: str
    error: str = ""


@dataclass
class MemberImportResult:
    rows: list[MemberImportRowResult] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    applied: bool = False

    @property
    def can_apply(self) -> bool:
        return (
            bool(self.rows)
            and not self.errors
            and not any(row.error for row in self.rows)
        )


class MemberImportService:
    UPLOAD_TIMEOUT = 3600

    @staticmethod
    def upload_key(user_id: str, token: str) -> str:
        return f"member-import:{user_id}:{token}"

    @classmethod
    def preview(
        cls, file: UploadedFile, user_id: str
    ) -> tuple[str | None, MemberImportResult]:
        data = CsvFileReader.read(file)
        result = cls.run(data=data, dry_run=True, actor_id=user_id)
        token = None
        if result.can_apply:
            token = uuid.uuid4().hex
            upload_cache.set(
                cls.upload_key(user_id=user_id, token=token), data, cls.UPLOAD_TIMEOUT
            )
        return token, result

    @classmethod
    def apply(cls, user_id: str, token: str) -> MemberImportResult:
        key = cls.upload_key(user_id=user_id, token=token)
        data = upload_cache.get(key)
        if data is None or not upload_cache.delete(key):
            raise TapirDataImportException(
                "Die geprüfte Datei ist abgelaufen. Bitte erneut hochladen."
            )
        return cls.run(data=data, dry_run=False, actor_id=user_id)

    @classmethod
    def run(cls, data: CsvData, dry_run: bool, actor_id: str) -> MemberImportResult:
        cache = {}
        result = MemberImportResult()
        missing = [
            column
            for column in MemberImporter.REQUIRED_COLUMNS
            if column not in data.headers
        ]
        unknown = [
            column for column in data.headers if column not in MemberImporter.COLUMNS
        ]
        if missing:
            result.errors.append("Fehlende Spalten: " + ", ".join(missing))
        if unknown:
            result.errors.append("Unbekannte Spalten: " + ", ".join(unknown))
        if result.errors:
            return result

        with transaction.atomic():
            for line, row in enumerate(data.rows, start=2):
                if not any(row.values()):
                    continue
                try:
                    with transaction.atomic():
                        member_no = DataImportUtils.parse_member_number(
                            value=row[MemberImportColumn.NUMBER], cache=cache
                        )
                        if member_no is None:
                            raise TapirDataImportException(
                                "Missing member number in column 'Nr'"
                            )
                        status = MemberImporter.import_member(
                            row=row,
                            update_existing=False,
                            dry_run=dry_run,
                            stdout=OutputWrapper(io.StringIO()),
                            allow_account_reuse=False,
                            cache=cache,
                        )
                        cls._attribute_import_logs(
                            member_no=member_no, status=status, actor_id=actor_id
                        )
                    label = {
                        MEMBER_IMPORT_STATUS_CREATED: "Neu",
                        MEMBER_IMPORT_STATUS_SKIPPED: "Bereits vorhanden – übersprungen",
                    }[status]
                    result.rows.append(MemberImportRowResult(line=line, status=label))
                except (TapirDataImportException, ValueError) as error:
                    result.rows.append(
                        MemberImportRowResult(
                            line=line, status="Fehler", error=str(error)
                        )
                    )

            if not result.rows:
                result.errors.append("Die Datei enthält keine Mitgliederzeilen.")
            if dry_run or not result.can_apply:
                transaction.set_rollback(True)
            else:
                result.applied = True
        return result

    @staticmethod
    def _attribute_import_logs(member_no: int, status: str, actor_id: str) -> None:
        if status != MEMBER_IMPORT_STATUS_CREATED:
            return
        # Account reuse is rejected above, so these logs belong to this import.
        LogEntry.objects.filter(
            user__member__member_no=member_no, actor__isnull=True
        ).update(actor_id=actor_id)

    @staticmethod
    def build_template() -> str:
        output = io.StringIO()
        output.write("\ufeff")
        writer = csv.writer(output, delimiter=";")
        writer.writerow(MemberImporter.COLUMNS)
        return output.getvalue()
