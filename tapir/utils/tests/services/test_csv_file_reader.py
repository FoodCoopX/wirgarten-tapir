from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from tapir.utils.exceptions import TapirDataImportException
from tapir.utils.services.csv_file_reader import CsvFileReader


class TestCsvFileReader(SimpleTestCase):
    def test_read_csvWithBomAndBlankRow_preservesLineNumbers(self):
        file = SimpleUploadedFile(
            "members.csv",
            "\ufeffNr;\u200bMailadresse\u00a0\n\n101;mika@example.test\n".encode(),
        )

        result = CsvFileReader.read(file)

        self.assertEqual(["Nr", "Mailadresse"], result.headers)
        self.assertEqual("", result.rows[0]["Nr"])
        self.assertEqual("101", result.rows[1]["Nr"])

    def test_read_invalidFiles_returnsImportError(self):
        for name, content in (
            ("members.csv", b'Nr;Mailadresse\n101;"unfinished'),
            ("members.csv", b"Nr;Nr\n101;102"),
            ("members.csv", b"Nr;Mailadresse\n101;mika@example.test;extra"),
            ("members.csv", b""),
            ("members.csv", b"Nr;Nachname\n101;M\xffller"),
            ("members.xlsx", b"not a CSV file"),
        ):
            with self.subTest(name=name):
                with self.assertRaises(TapirDataImportException):
                    CsvFileReader.read(SimpleUploadedFile(name, content))
