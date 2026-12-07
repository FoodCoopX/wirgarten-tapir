import csv
import io
from dataclasses import dataclass, field

from django.core.files.uploadedfile import UploadedFile
from django.core.management.base import OutputWrapper
from django.db import transaction

from tapir.accounts.models import TapirUser
from tapir.utils.config import (
    MEMBER_IMPORT_STATUS_CREATED,
    MEMBER_IMPORT_STATUS_SKIPPED,
)
from tapir.utils.exceptions import TapirDataImportException
from tapir.utils.services.data_import_csv_reader import DataImportCsvReader
from tapir.utils.services.data_import_utils import DataImportUtils
from tapir.utils.services.member_import_column import MemberImportColumn
from tapir.utils.services.member_importer import MemberImporter


@dataclass
class MemberImportRowResult:
    line: int
    member_number: str
    full_name: str
    status: str = ""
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


class MemberCsvUploadService:
    @classmethod
    def run(
        cls, file: UploadedFile, dry_run: bool, actor: TapirUser
    ) -> MemberImportResult:
        data = DataImportCsvReader.read(file=file)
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
                if DataImportUtils.is_row_empty(row):
                    continue
                result.rows.append(
                    cls.import_row(
                        row=row, line=line, dry_run=dry_run, actor=actor, cache=cache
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
    def import_row(
        row: dict[str, str], line: int, dry_run: bool, actor: TapirUser, cache: dict
    ) -> MemberImportRowResult:
        result = MemberImportRowResult(
            line=line,
            member_number=row[MemberImportColumn.NUMBER],
            full_name=" ".join(
                DataImportUtils.normalize_cell(row.get(column))
                for column in (
                    MemberImportColumn.FIRST_NAME,
                    MemberImportColumn.LAST_NAME,
                )
            ).strip(),
        )
        try:
            with transaction.atomic():
                status = MemberImporter.import_member(
                    row=row,
                    update_existing=False,
                    dry_run=dry_run,
                    stdout=OutputWrapper(io.StringIO()),
                    allow_account_reuse=False,
                    cache=cache,
                    actor=actor,
                )
            result.status = {
                MEMBER_IMPORT_STATUS_CREATED: "Neu",
                MEMBER_IMPORT_STATUS_SKIPPED: "Bereits vorhanden – übersprungen",
            }[status]
        except (TapirDataImportException, ValueError) as error:
            result.status = "Fehler"
            result.error = str(error)
        return result

    @staticmethod
    def build_template() -> str:
        output = io.StringIO()
        output.write("\ufeff")
        writer = csv.writer(output, delimiter=";")
        writer.writerow(MemberImporter.COLUMNS)
        return output.getvalue()
