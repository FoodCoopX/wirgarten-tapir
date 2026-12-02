import csv
import io
from collections.abc import Iterable
from dataclasses import dataclass

from django.core.files.uploadedfile import UploadedFile

from tapir.utils.exceptions import TapirDataImportException
from tapir.utils.services.data_import_utils import DataImportUtils


@dataclass
class CsvData:
    headers: list[str]
    rows: list[dict[str, str]]


class CsvFileReader:
    @classmethod
    def read(cls, file: UploadedFile) -> CsvData:
        if not file.name.lower().endswith(".csv"):
            raise TapirDataImportException("Bitte eine CSV-Datei hochladen.")
        try:
            return cls.read_rows(
                csv.reader(
                    io.StringIO(file.read().decode("utf-8-sig"), newline=""),
                    delimiter=";",
                    strict=True,
                )
            )
        except (UnicodeDecodeError, csv.Error) as error:
            raise TapirDataImportException(
                "Die CSV-Datei kann nicht gelesen werden. Bitte UTF-8 und Semikolon als Trennzeichen verwenden."
            ) from error

    @staticmethod
    def read_rows(rows: Iterable[list[str]]) -> CsvData:
        rows = iter(rows)
        headers = [DataImportUtils.clean_field_name(value) for value in next(rows, [])]
        if not any(headers):
            raise TapirDataImportException(
                "Die Tabelle hat keine Spaltenüberschriften."
            )
        named_headers = [header for header in headers if header]
        if len(named_headers) != len(set(named_headers)):
            raise TapirDataImportException(
                "Eine Spaltenüberschrift kommt mehrfach vor."
            )

        result = []
        for line, values in enumerate(rows, start=2):
            if not any(value.strip() for value in values):
                result.append(dict.fromkeys(named_headers, ""))
                continue
            if len(values) > len(headers) or any(
                not header and value.strip() for header, value in zip(headers, values)
            ):
                raise TapirDataImportException(
                    f"Zeile {line}: Werte ohne Spaltenüberschrift."
                )
            values += [""] * (len(headers) - len(values))
            result.append(
                {header: value for header, value in zip(headers, values) if header}
            )
        return CsvData(headers=named_headers, rows=result)
