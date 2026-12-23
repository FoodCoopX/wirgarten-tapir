from tapir.core.services.mailman.html_to_text_converter import HtmlToTextConverter
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestConvert(TapirUnitTest):
    def test_convert_newsletterLayout_returnsReadableText(self):
        html = """<html><head><title>Newsletter</title><style>p { margin: 0; }</style></head>
        <body><table><tr><td><h1>Newsletter</h1></td></tr><tr><td>
        <p>Liebe Mitglieder,</p>
        <p>am <strong>Samstag</strong> ist
        Hoffest.</p>
        <p>Viele Gr&uuml;&szlig;e<br>Minttu</p>
        </td></tr></table></body></html>"""

        self.assertEqual(
            "Newsletter\n\nLiebe Mitglieder,\n\nam Samstag ist Hoffest.\n\nViele Grüße\nMinttu",
            HtmlToTextConverter.convert(html),
        )

    def test_convert_linkWithText_appendsUrlInBrackets(self):
        self.assertEqual(
            "Mehr Infos auf unserer Webseite (https://example.com/hoffest).",
            HtmlToTextConverter.convert(
                '<p>Mehr Infos <a href="https://example.com/hoffest">auf unserer Webseite</a>.</p>'
            ),
        )

    def test_convert_linkTextIsTheUrl_doesntRepeatUrl(self):
        self.assertEqual(
            "https://example.com und info@example.com",
            HtmlToTextConverter.convert(
                '<a href="https://example.com">https://example.com</a> und '
                '<a href="mailto:info@example.com">info@example.com</a>'
            ),
        )

    def test_convert_linkWithoutText_showsOnlyUrl(self):
        self.assertEqual(
            "Logo (https://example.com)",
            HtmlToTextConverter.convert(
                'Logo <a href="https://example.com"><img alt="Logo"></a>'
            ),
        )

    def test_convert_anchorLink_doesntAppendAnchor(self):
        self.assertEqual(
            "Nach oben",
            HtmlToTextConverter.convert('<a href="#top">Nach oben</a>'),
        )

    def test_convert_hiddenElements_areRemoved(self):
        self.assertEqual(
            "Sichtbar",
            HtmlToTextConverter.convert(
                '<div style="display: none">Vorschautext<span style="DISPLAY:none">'
                "Mehr</span></div><script>alert(1)</script><p>Sichtbar</p>"
            ),
        )

    def test_convert_table_keepsColumnsAligned(self):
        self.assertEqual(
            "A      Rechts\nLinks  B",
            HtmlToTextConverter.convert(
                "<table><tr><td>A</td><td>Rechts</td></tr>"
                "<tr><td>Links</td><td>B</td></tr></table>"
            ),
        )

    def test_convert_preformattedText_keepsLineBreaks(self):
        self.assertEqual(
            "Zeile 1\nZeile 2",
            HtmlToTextConverter.convert("<pre>Zeile 1\nZeile 2</pre>"),
        )

    def test_convert_noContent_returnsEmptyString(self):
        self.assertEqual("", HtmlToTextConverter.convert("  "))
        self.assertEqual("", HtmlToTextConverter.convert("<!-- Kommentar -->"))
