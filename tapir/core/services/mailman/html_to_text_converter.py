import re

from inscriptis.html_engine import Inscriptis
from lxml.etree import ParserError
from lxml.html import HtmlElement, document_fromstring


class HtmlToTextConverter:
    @classmethod
    def convert(cls, html: str) -> str:
        if html.strip() == "":
            return ""
        try:
            document = document_fromstring(html)
        except ParserError:
            return ""
        cls._append_link_urls(document)
        return cls._clean_up_lines(Inscriptis(document).get_text())

    @classmethod
    def _append_link_urls(cls, document: HtmlElement):
        for link in document.iter("a"):
            url = link.get("href", "").strip()
            if url == "" or url.startswith("#"):
                continue
            text = link.text_content().strip()
            if text in [url, url.removeprefix("mailto:")]:
                continue
            cls._append_text(element=link, text=f" ({url})" if text else f"({url})")

    @staticmethod
    def _append_text(element: HtmlElement, text: str):
        if len(element) == 0:
            element.text = (element.text or "") + text
            return
        last_child = element[-1]
        last_child.tail = (last_child.tail or "") + text

    @staticmethod
    def _clean_up_lines(text: str) -> str:
        lines = [line.rstrip() for line in text.split("\n")]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
