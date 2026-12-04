"""Renders an invoice to a plain PDF.

The PDF is produced from the frozen invoice snapshot and the INVOICE/SITE parameters.
"""

from decimal import ROUND_HALF_UP, Decimal

import weasyprint
from django.template.loader import render_to_string

from tapir.configuration.parameter import get_parameter_value
from tapir.generic_exports.services.tapir_url_fetcher import TapirUrlFetcher
from tapir.invoice.config import INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_item_description import parse_item_description
from tapir.invoice.services.invoice_settings_validator import split_postcode_and_city
from tapir.wirgarten.models import ExportedFile
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.file_export import export_file

INVOICE_PDF_TEMPLATE_NAME = "invoice/invoice_pdf.html"
TWO_PLACES = Decimal("0.01")


class InvoicePdfRenderer:
    @classmethod
    def render_invoice(cls, invoice: Invoice, cache: dict) -> ExportedFile:
        """Renders the invoice and stores the PDF in ``invoice.pdf_file``."""
        context = cls.build_context(invoice=invoice, cache=cache)
        html = render_to_string(INVOICE_PDF_TEMPLATE_NAME, context)
        document = weasyprint.HTML(string=html, url_fetcher=TapirUrlFetcher()).render()

        document_name = (
            "Gutschrift"
            if invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
            else "Rechnung"
        )
        pdf_file = export_file(
            filename=f"{document_name} {invoice.number}.pdf",
            filetype=ExportedFile.FileType.PDF,
            content=document.write_pdf(),
            send_email=False,
            cache=cache,
        )

        invoice.pdf_file = pdf_file
        invoice.save(update_fields=["pdf_file", "updated_at"])

        return pdf_file

    @classmethod
    def build_context(
        cls,
        invoice: Invoice,
        cache: dict,
    ) -> dict:
        items = list(invoice.items.all())
        is_credit_note = invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        item_contexts = [
            cls._build_item_context(item=item, is_credit_note=is_credit_note)
            for item in items
        ]
        tax_groups = cls._build_tax_groups(items=item_contexts)
        title = cls._build_title(invoice=invoice, cache=cache)
        return {
            "invoice": invoice,
            "items": item_contexts,
            "tax_groups": tax_groups,
            "totals": cls._build_totals(items=item_contexts, tax_groups=tax_groups),
            "company": cls._build_company(cache=cache),
            "member": cls._build_member(invoice=invoice),
            "title": title,
            "is_credit_note": is_credit_note,
            # The corrected invoice (BT-25), only set on a credit note.
            "reference_invoice": invoice.references_invoice,
            # PDF/A requires the info dictionary and the XMP to agree, so the template writes
            # this into <title> and the XMP into dc:title.
            "pdf_title": f"{title} {invoice.number or ''}".strip(),
            # Mirror what WeasyPrint puts into the info dictionary, for the same reason.
            "intro_text": cls._build_intro_text(invoice=invoice, cache=cache),
            "footer_text": get_parameter_value(
                key=ParameterKeys.INVOICE_PDF_FOOTER_TEXT, cache=cache
            ),
            "legal_footer_text": get_parameter_value(
                key=ParameterKeys.INVOICE_PDF_LEGAL_FOOTER_TEXT, cache=cache
            ),
            "payment_terms": cls._build_payment_terms(invoice=invoice, cache=cache),
        }

    @classmethod
    def _build_title(cls, invoice: Invoice, cache: dict) -> str:
        key = (
            ParameterKeys.INVOICE_PDF_CREDIT_TITLE
            if invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
            else ParameterKeys.INVOICE_PDF_TITLE
        )
        return get_parameter_value(key=key, cache=cache)

    @classmethod
    def _build_payment_terms(cls, invoice: Invoice, cache: dict) -> str:
        key = (
            ParameterKeys.INVOICE_PDF_CREDIT_PAYMENT_TERMS_TEXT
            if invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
            else ParameterKeys.INVOICE_PDF_PAYMENT_TERMS_TEXT
        )
        return get_parameter_value(key=key, cache=cache) or ""

    @classmethod
    def _build_item_context(cls, item: InvoiceItem, is_credit_note: bool) -> dict:
        product_name, period_text = parse_item_description(item.description)
        # A credit note is printed as a positive amount (a Kaufpreisminderung), while its stored
        # positions are negative; the sign flips the snapshot for the document.
        sign = -1 if is_credit_note else 1
        return {
            "description": item.description,
            "product_name": product_name,
            "period_text": period_text,
            "kind": item.kind,
            "quantity": item.quantity,
            "unit_price_net": sign * item.unit_price_net,
            "unit_price_gross": (
                sign * (item.unit_price_net * (1 + item.tax_rate / 100))
            ).quantize(TWO_PLACES, rounding=ROUND_HALF_UP),
            "tax_rate": item.tax_rate,
            "amount_net": sign * item.amount_net,
            "amount_gross": sign * item.amount_gross,
        }

    @classmethod
    def _build_tax_groups(cls, items: list[dict]) -> list[dict]:
        groups: dict[Decimal, dict] = {}
        for item in items:
            group = groups.setdefault(
                item["tax_rate"],
                {
                    "tax_rate": item["tax_rate"],
                    "net": Decimal(0),
                    "tax": Decimal(0),
                    "gross": Decimal(0),
                },
            )
            group["net"] += item["amount_net"]
            group["gross"] += item["amount_gross"]
        for group in groups.values():
            group["tax"] = (group["gross"] - group["net"]).quantize(
                TWO_PLACES, rounding=ROUND_HALF_UP
            )
        return sorted(groups.values(), key=lambda group: group["tax_rate"])

    @classmethod
    def _build_totals(cls, items: list[dict], tax_groups: list[dict]) -> dict:
        return {
            "net": sum(
                (item["amount_net"] for item in items), start=Decimal(0)
            ).quantize(TWO_PLACES),
            "tax": sum(
                (group["tax"] for group in tax_groups), start=Decimal(0)
            ).quantize(TWO_PLACES),
            "gross": sum(
                (item["amount_gross"] for item in items), start=Decimal(0)
            ).quantize(TWO_PLACES),
        }

    @classmethod
    def _build_company(cls, cache: dict) -> dict:
        def parameter(key: str) -> str:
            return get_parameter_value(key=key, cache=cache) or ""

        postcode, city = split_postcode_and_city(parameter(ParameterKeys.SITE_CITY))
        return {
            "name": parameter(ParameterKeys.SITE_NAME),
            "street": parameter(ParameterKeys.SITE_STREET),
            "postcode": postcode,
            "city": city,
            "email": parameter(ParameterKeys.SITE_EMAIL),
            "website": parameter(ParameterKeys.SITE_WEBSITE_LINK)
            or parameter(ParameterKeys.SITE_FAQ_LINK),
            "contact_name": parameter(ParameterKeys.SITE_ADMIN_NAME),
            "contact_phone": parameter(ParameterKeys.SITE_ADMIN_TELEPHONE),
            "vat_id": parameter(ParameterKeys.INVOICE_VAT_ID),
            "tax_number": parameter(ParameterKeys.INVOICE_TAX_NUMBER),
            "iban": parameter(ParameterKeys.PAYMENT_ORGANISATION_IBAN),
            "bic": parameter(ParameterKeys.PAYMENT_ORGANISATION_BIC),
            "bank_name": parameter(ParameterKeys.PAYMENT_ORGANISATION_BANK_NAME),
        }

    @classmethod
    def _build_member(cls, invoice: Invoice) -> dict:
        member = invoice.member
        return {
            "name": f"{member.first_name} {member.last_name}".strip(),
            "street": member.street or "",
            "street_2": member.street_2 or "",
            "postcode": member.postcode or "",
            "city": member.city or "",
            "member_number": "" if member.member_no is None else str(member.member_no),
        }

    @classmethod
    def _build_intro_text(cls, invoice: Invoice, cache: dict) -> str:
        """The intro above the items; the tokens are filled from the member and the reference."""
        is_credit_note = invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        intro_text = (
            get_parameter_value(
                key=(
                    ParameterKeys.INVOICE_PDF_CREDIT_INTRO_TEXT
                    if is_credit_note
                    else ParameterKeys.INVOICE_PDF_INTRO_TEXT
                ),
                cache=cache,
            )
            or ""
        )
        reference = invoice.references_invoice
        replacements = {"{vorname}": invoice.member.first_name or ""}
        if is_credit_note:
            replacements["{rechnungsnummer}"] = (
                reference.number or "" if reference is not None else ""
            )
            replacements["{rechnungsdatum}"] = (
                reference.invoice_date.strftime("%d.%m.%Y")
                if reference is not None
                else ""
            )
        for token, value in replacements.items():
            intro_text = intro_text.replace(token, value)
        return intro_text.strip()
