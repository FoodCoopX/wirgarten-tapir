import re

from tapir.payments.services.pain_008_xml_string_generator import (
    Pain008XmlStringGenerator,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestSanitizeText(TapirUnitTest):
    def test_sanitizeText_germanCharacters_replacedWithTranscription(self):
        self.assertEqual(
            "Oel Aerger Ueber Strasse und mehr",
            Pain008XmlStringGenerator.sanitize_text("Öl Ärger Über Straße & mehr"),
        )

    def test_sanitizeText_allowedCharacters_keptUnchanged(self):
        text = "aZ09 /-?:().,'+"

        self.assertEqual(text, Pain008XmlStringGenerator.sanitize_text(text))

    def test_sanitizeText_anyCharacter_resultOnlyContainsEpcCharacters(self):
        hostile_text = "".join(
            chr(code_point)
            for code_point in range(0x3000)
            if not 0xD800 <= code_point <= 0xDFFF
        )

        result = Pain008XmlStringGenerator.sanitize_text(hostile_text)

        self.assertRegex(result, re.compile(r"^[A-Za-z0-9/\-?:().,'+ ]*$"))
        self.assertNotIn("  ", result)
