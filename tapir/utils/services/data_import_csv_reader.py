import csv
import io
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import zip_longest

from django.core.files.uploadedfile import UploadedFile

from tapir.utils.exceptions import TapirDataImportException
from tapir.utils.services.data_import_utils import DataImportUtils


@dataclass
class DataImportCsvData:
    headers: list[str]
    rows: list[dict[str, str]]


class DataImportCsvReader:
    @classmethod
    def read(cls, file: UploadedFile) -> DataImportCsvData:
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
        except UnicodeDecodeError as error:
            raise TapirDataImportException(
                "Die CSV-Datei ist nicht UTF-8-kodiert. Bitte als CSV (UTF-8) speichern."
            ) from error
        except csv.Error as error:
            raise TapirDataImportException(
                f"Die CSV-Datei ist ungültig: {error}"
            ) from error

    @staticmethod
    def read_rows(rows: Iterable[list[str]]) -> DataImportCsvData:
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
            row = {}
            for header, value in zip_longest(headers, values, fillvalue=""):
                if header:
                    row[header] = value
                elif value.strip():
                    raise TapirDataImportException(
                        f"Zeile {line}: Werte ohne Spaltenüberschrift."
                    )
            result.append(row)
        return DataImportCsvData(headers=named_headers, rows=result)
