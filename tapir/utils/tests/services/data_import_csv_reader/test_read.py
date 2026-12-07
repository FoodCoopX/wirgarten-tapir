from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from tapir.utils.exceptions import TapirDataImportException
from tapir.utils.services.data_import_csv_reader import DataImportCsvReader


class TestRead(SimpleTestCase):
    def test_read_csvWithBomAndBlankRow_preservesLineNumbers(self):
        file = SimpleUploadedFile(
            "members.csv",
            "\ufeffNr;\u200bMailadresse\u00a0\n\n101;mika@example.test\n".encode(),
        )

        result = DataImportCsvReader.read(file=file)

        self.assertEqual(["Nr", "Mailadresse"], result.headers)
        self.assertEqual("", result.rows[0]["Nr"])
        self.assertEqual("101", result.rows[1]["Nr"])

    def test_read_unclosedQuotes_explainsInvalidCsv(self):
        file = SimpleUploadedFile("members.csv", b'Nr;Mailadresse\n101;"unfinished')

        with self.assertRaisesMessage(
            TapirDataImportException,
            "Die CSV-Datei ist ungültig: unexpected end of data",
        ):
            DataImportCsvReader.read(file=file)

    def test_read_invalidEncoding_requestsUtf8(self):
        file = SimpleUploadedFile("members.csv", b"Nr;Nachname\n101;M\xffller")

        with self.assertRaisesMessage(
            TapirDataImportException,
            "Die CSV-Datei ist nicht UTF-8-kodiert. Bitte als CSV (UTF-8) speichern.",
        ):
            DataImportCsvReader.read(file=file)

    def test_read_duplicateHeaders_namesHeaderProblem(self):
        file = SimpleUploadedFile("members.csv", b"Nr;Nr\n101;102")

        with self.assertRaisesMessage(
            TapirDataImportException, "Eine Spaltenüberschrift kommt mehrfach vor."
        ):
            DataImportCsvReader.read(file=file)

    def test_read_valueWithoutHeader_namesItsLine(self):
        file = SimpleUploadedFile(
            "members.csv", b"Nr;Mailadresse\n101;mika@example.test;extra"
        )

        with self.assertRaisesMessage(
            TapirDataImportException, "Zeile 2: Werte ohne Spaltenüberschrift."
        ):
            DataImportCsvReader.read(file=file)

    def test_read_emptyFile_namesMissingHeaders(self):
        file = SimpleUploadedFile("members.csv", b"")

        with self.assertRaisesMessage(
            TapirDataImportException, "Die Tabelle hat keine Spaltenüberschriften."
        ):
            DataImportCsvReader.read(file=file)

    def test_read_workbook_requestsCsv(self):
        file = SimpleUploadedFile("members.xlsx", b"not a CSV file")

        with self.assertRaisesMessage(
            TapirDataImportException, "Bitte eine CSV-Datei hochladen."
        ):
            DataImportCsvReader.read(file=file)
