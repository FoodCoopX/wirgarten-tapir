"""Renders an invoice to PDF and, optionally, to a Factur-X/ZUGFeRD PDF/A-3.

Both documents are produced from the frozen invoice snapshot and the INVOICE/SITE parameters, so
what the member sees and what a validator reads come from the same data.

The PDF comes out of WeasyPrint; the ZUGFeRD variant additionally carries the machine readable
XML (see :class:`~tapir.invoice.services.zugferd_metadata_builder.ZugferdMetadataBuilder`):

    document.metadata.attachments = [Attachment(string=factur_x_xml, name="factur-x.xml",
                                                relationship="Data")]
    document.metadata.xmp_metadata = [rdf_bytes]
    document.write_pdf(pdf_variant="pdf/a-3b")

:See: https://doc.courtbouillon.org/weasyprint/stable/common_use_cases.html#factur-x-zugferd-electronic-invoices

The value of the parameter ``INVOICE_PDF_KIND`` picks the variant: "zugferd" writes the plain PDF
plus the PDF/A-3b with the e-invoice part, "minimal" writes a single, smaller PDF without the
e-invoice part (smaller images, JPEG quality 60).
"""

import logging
from decimal import ROUND_HALF_UP, Decimal

import requests
import weasyprint
from django.template.loader import render_to_string

from tapir.configuration.parameter import get_parameter_value
from tapir.generic_exports.services.tapir_url_fetcher import TapirUrlFetcher
from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PDF_KIND_MINIMAL,
    INVOICE_TAX_CATEGORY_EXEMPT,
    INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
    INVOICE_TAX_CATEGORY_STANDARD,
    INVOICE_TAX_CATEGORY_ZERO_RATED,
    INVOICE_TAX_REGIME_SECTION_19,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_tax_service import InvoiceTaxService
from tapir.invoice.services.invoice_item_description import parse_item_description
from tapir.invoice.services.invoice_settings_validator import (
    InvoiceSettingsValidator,
    split_postcode_and_city,
)
from tapir.invoice.services.mustang_validator import MustangValidator
from tapir.invoice.services.zugferd_metadata_builder import (
    FACTUR_X_FILE_NAME,
    ZugferdMetadataBuilder,
)
from tapir.wirgarten.models import ExportedFile
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.file_export import export_file

INVOICE_PDF_TEMPLATE_NAME = "invoice/invoice_pdf.html"
PDF_A_3B_VARIANT = "pdf/a-3b"
TWO_PLACES = Decimal("0.01")

logger = logging.getLogger(__name__)


# Options of the minimal variant: the template has no photos, so the logo is what gets optimised.
MINIMAL_JPEG_QUALITY = 60


class InvoicePdfRenderer:
    @classmethod
    def render_invoice(
        cls, invoice: Invoice, cache: dict, with_zugferd: bool | None = None
    ) -> tuple[ExportedFile, ExportedFile | None]:
        """
        Renders the invoice and stores the files.

        The visible PDF always goes into ``invoice.pdf_file``; with ZUGFeRD the same document is
        written a second time as PDF/A-3 with the embedded Factur-X XML and stored in
        ``invoice.zugferd_file``. ``with_zugferd`` defaults to the parameter
        ``INVOICE_PDF_KIND``, where "minimal" switches the e-invoice part off and keeps the plain
        PDF small (see ``_build_pdf_options``).
        """
        if with_zugferd is None:
            with_zugferd = not cls._uses_minimal_pdf_kind(cache=cache)
        context = cls.build_context(invoice=invoice, cache=cache)
        html = render_to_string(INVOICE_PDF_TEMPLATE_NAME, context)
        document = weasyprint.HTML(string=html, url_fetcher=TapirUrlFetcher()).render()
        pdf_options = cls._build_pdf_options(cache=cache)

        document_name = (
            "Gutschrift"
            if invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
            else "Rechnung"
        )
        pdf_file = export_file(
            filename=f"{document_name} {invoice.number}.pdf",
            filetype=ExportedFile.FileType.PDF,
            content=document.write_pdf(**pdf_options),
            send_email=False,
            cache=cache,
        )

        zugferd_file = None
        tax_categories = {item["tax_category"] for item in context["items"]}
        missing_settings = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache=cache, member=invoice.member, tax_categories=tax_categories
        )
        if with_zugferd and missing_settings:
            # Hard gate: a ZUGFeRD file the validator would reject is worse than none, and the
            # plain PDF is produced either way.
            logger.error(
                "Not building the ZUGFeRD file for invoice %s; missing: %s",
                invoice.number,
                "; ".join(missing_settings),
            )
        elif with_zugferd:
            cls.attach_zugferd_metadata(
                document=document, invoice=invoice, context=context
            )
            zugferd_file = export_file(
                filename=f"{document_name} {invoice.number} (ZUGFeRD).pdf",
                filetype=ExportedFile.FileType.PDF,
                content=document.write_pdf(pdf_variant=PDF_A_3B_VARIANT),
                send_email=False,
                cache=cache,
            )

        invoice.pdf_file = pdf_file
        invoice.zugferd_file = zugferd_file
        invoice.save(update_fields=["pdf_file", "zugferd_file", "updated_at"])
        if get_parameter_value(
            key=ParameterKeys.INVOICE_VALIDATE_RENDERED_PDF, cache=cache
        ):
            if invoice.zugferd_file is None:
                # A plain PDF carries no e-invoice data, so there is nothing Mustang could check.
                logger.info(
                    "Not validating invoice %s: no ZUGFeRD file was written.",
                    invoice.number,
                )
            else:
                cls.validate_rendered_pdf(
                    invoice=invoice,
                    pdf_bytes=bytes(invoice.zugferd_file.file),
                )

        return pdf_file, zugferd_file

    @classmethod
    def validate_rendered_pdf(cls, invoice: Invoice, pdf_bytes: bytes) -> None:
        """
        Ask the Mustang validator about the file that was just written (parameter gated).

        A missing validator is reported and skipped: validation must never stop invoicing.
        """
        if not MustangValidator.is_available():
            logger.warning(
                "Not validating invoice %s: no Mustang validator reachable.",
                invoice.number,
            )
            return

        try:
            result = MustangValidator.validate(
                content=pdf_bytes, file_name=f"invoice-{invoice.id}.pdf"
            )
        except requests.RequestException as error:
            # Validation must never stop invoicing: a validator that is up but unhappy is reported
            # instead of failing the render.
            logger.warning("Could not validate invoice %s: %s", invoice.number, error)
            return

        if not result.valid:
            logger.error(
                "Invoice %s did not validate: %s",
                invoice.number,
                "; ".join(result.errors) or result.report,
            )
        elif result.notices:
            logger.warning(
                "Invoice %s is a valid EN 16931 document, but with %s notice(s): %s",
                invoice.number,
                len(result.notices),
                "; ".join(result.notices),
            )
        else:
            logger.info("Invoice %s is a valid EN 16931 document.", invoice.number)

    @classmethod
    def attach_zugferd_metadata(cls, document, invoice: Invoice, context: dict) -> None:
        document.metadata.attachments = [
            weasyprint.Attachment(
                string=ZugferdMetadataBuilder.build_factur_x_xml(
                    invoice=invoice, context=context
                ).decode("utf-8"),
                name=FACTUR_X_FILE_NAME,
                relationship="Data",
            )
        ]
        document.metadata.xmp_metadata = [
            ZugferdMetadataBuilder.build_rdf_metadata(context=context)
        ]

    @classmethod
    def build_context(
        cls,
        invoice: Invoice,
        cache: dict,
        items: list[InvoiceItem] | None = None,
        is_preview: bool = False,
    ) -> dict:
        """``items`` lets the caller pass the positions of an invoice that is not stored yet."""
        if items is None:
            items = list(invoice.items.all())
        is_credit_note = invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        item_contexts = [
            cls._build_item_context(item=item, is_credit_note=is_credit_note)
            for item in items
        ]
        tax_groups = cls._build_tax_groups(items=item_contexts)
        is_out_of_scope_document = len(item_contexts) > 0 and all(
            item["tax_category"] == INVOICE_TAX_CATEGORY_OUT_OF_SCOPE
            for item in item_contexts
        )
        tax_regime = invoice.tax_regime or (
            InvoiceTaxService.get_tax_regime(cache=cache) if is_preview else ""
        )
        is_section_19_document = tax_regime == INVOICE_TAX_REGIME_SECTION_19
        tax_note = invoice.tax_note
        if is_preview:
            tax_note = (
                InvoiceTaxService.get_tax_note(cache=cache)
                if any(
                    item["tax_category"] != INVOICE_TAX_CATEGORY_OUT_OF_SCOPE
                    for item in item_contexts
                )
                else ""
            )
        title = cls._build_title(invoice=invoice, cache=cache)
        return {
            "invoice": invoice,
            "items": item_contexts,
            "tax_groups": tax_groups,
            "totals": cls._build_totals(items=item_contexts, tax_groups=tax_groups),
            "company": cls._build_company(
                cache=cache,
                show_vat_id=not (is_out_of_scope_document or is_section_19_document),
            ),
            "is_out_of_scope_document": is_out_of_scope_document,
            # O carries no rate (BR-O-05) and net equals gross: the PDF prints no VAT column and
            # no net/VAT breakdown, only the total amount, while the ZUGFeRD XML keeps its
            # ApplicableTradeTax entry.
            "show_vat": not is_out_of_scope_document,
            "is_section_19_document": is_section_19_document,
            "tax_note": tax_note,
            "member": cls._build_member(invoice=invoice, cache=cache),
            "title": title,
            "is_credit_note": is_credit_note,
            # The corrected invoice (BT-25), only set on a credit note.
            "reference_invoice": invoice.references_invoice,
            # PDF/A requires the info dictionary and the XMP to agree, so the template writes
            # this into <title> and the XMP into dc:title.
            "pdf_title": f"{title} {invoice.number or ''}".strip(),
            # Mirror what WeasyPrint puts into the info dictionary, for the same reason.
            "producer": f"WeasyPrint {weasyprint.__version__}",
            "buyer_reference": cls._build_buyer_reference(invoice=invoice, cache=cache),
            "intro_text": cls._build_intro_text(invoice=invoice, cache=cache),
            "footer_text": get_parameter_value(
                key=ParameterKeys.INVOICE_PDF_FOOTER_TEXT, cache=cache
            ),
            "legal_footer_text": get_parameter_value(
                key=ParameterKeys.INVOICE_PDF_LEGAL_FOOTER_TEXT, cache=cache
            ),
            "payment_terms": cls._build_payment_terms(invoice=invoice, cache=cache),
            "is_preview": is_preview,
        }

    @classmethod
    def render_preview_pdf(
        cls, invoice: Invoice, items: list[InvoiceItem], cache: dict
    ) -> bytes:
        """
        The PDF of an invoice that does not exist yet: no number, no ZUGFeRD part, no files.

        The member page uses it for the invoices that are still to come: the positions are the ones
        the builder would produce for the estimated payments, the document carries a "VORSCHAU" mark
        and nothing is written to the database.
        """
        context = cls.build_context(
            invoice=invoice, cache=cache, items=items, is_preview=True
        )
        html = render_to_string(INVOICE_PDF_TEMPLATE_NAME, context)
        document = weasyprint.HTML(string=html, url_fetcher=TapirUrlFetcher()).render()
        return document.write_pdf(**cls._build_pdf_options(cache=cache))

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
        # positions are negative; the sign flips the snapshot for the document and the ZUGFeRD.
        sign = -1 if is_credit_note else 1
        tax_category = item.effective_tax_category
        tax_rate_label = cls._tax_rate_label(
            tax_category=tax_category, tax_rate=item.tax_rate
        )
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
            "tax_category": tax_category,
            "tax_rate": item.tax_rate,
            "tax_rate_label": tax_rate_label,
            "tax_exemption_reason": item.tax_exemption_reason,
            "tax_exemption_reason_code": item.tax_exemption_reason_code,
            "amount_net": sign * item.amount_net,
            "amount_gross": sign * item.amount_gross,
        }

    @staticmethod
    def _tax_rate_label(tax_category: str, tax_rate: Decimal) -> str:
        rate = f"{tax_rate:.2f}".replace(".", ",")
        if tax_category == INVOICE_TAX_CATEGORY_EXEMPT:
            return "steuerfrei"
        if tax_category == INVOICE_TAX_CATEGORY_OUT_OF_SCOPE:
            return "nicht steuerbar"
        return f"{rate} %"

    @classmethod
    def _build_tax_groups(cls, items: list[dict]) -> list[dict]:
        groups: dict[tuple[str, Decimal], dict] = {}
        for item in items:
            key = (item["tax_category"], item["tax_rate"])
            group = groups.setdefault(
                key,
                {
                    "tax_category": item["tax_category"],
                    "tax_rate": item["tax_rate"],
                    "reason": "",
                    "reason_code": "",
                    "net": Decimal(0),
                    "tax": Decimal(0),
                    "gross": Decimal(0),
                },
            )
            group["net"] += item["amount_net"]
            group["gross"] += item["amount_gross"]
            if not group["reason"] and item["tax_exemption_reason"]:
                group["reason"] = item["tax_exemption_reason"]
            if not group["reason_code"] and item["tax_exemption_reason_code"]:
                group["reason_code"] = item["tax_exemption_reason_code"]

        for group in groups.values():
            group["tax"] = (group["gross"] - group["net"]).quantize(
                TWO_PLACES, rounding=ROUND_HALF_UP
            )
            rate = f"{group['tax_rate']:.2f}".replace(".", ",")
            category = group["tax_category"]
            if category == INVOICE_TAX_CATEGORY_STANDARD:
                group["label"] = f"zzgl. {rate} % MwSt"
            elif category == INVOICE_TAX_CATEGORY_ZERO_RATED:
                group["label"] = f"{rate} % MwSt"
            elif category == INVOICE_TAX_CATEGORY_EXEMPT:
                group["label"] = "steuerfrei"
            else:
                group["label"] = group["reason"] or "nicht steuerbar"
                group["reason"] = ""

        order = {
            INVOICE_TAX_CATEGORY_STANDARD: 0,
            INVOICE_TAX_CATEGORY_ZERO_RATED: 1,
            INVOICE_TAX_CATEGORY_EXEMPT: 2,
            INVOICE_TAX_CATEGORY_OUT_OF_SCOPE: 3,
        }
        return sorted(
            groups.values(),
            key=lambda group: (order[group["tax_category"]], group["tax_rate"]),
        )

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
    def _build_company(cls, cache: dict, show_vat_id: bool = True) -> dict:
        def parameter(key: str) -> str:
            return get_parameter_value(key=key, cache=cache) or ""

        postcode, city = split_postcode_and_city(parameter(ParameterKeys.SITE_CITY))
        return {
            "name": parameter(ParameterKeys.SITE_NAME),
            "street": parameter(ParameterKeys.SITE_STREET),
            "postcode": postcode,
            "city": city,
            "email": parameter(ParameterKeys.SITE_EMAIL),
            "phone": parameter(ParameterKeys.SITE_ADMIN_TELEPHONE),
            "website": parameter(ParameterKeys.SITE_WEBSITE_LINK)
            or parameter(ParameterKeys.SITE_FAQ_LINK),
            "contact_name": parameter(ParameterKeys.SITE_ADMIN_NAME),
            "contact_phone": parameter(ParameterKeys.SITE_ADMIN_TELEPHONE),
            "contact_email": parameter(ParameterKeys.SITE_ADMIN_EMAIL),
            "show_vat_id": show_vat_id,
            "vat_id": parameter(ParameterKeys.INVOICE_VAT_ID),
            "tax_number": parameter(ParameterKeys.INVOICE_TAX_NUMBER),
            "iban": parameter(ParameterKeys.PAYMENT_ORGANISATION_IBAN),
            "bic": parameter(ParameterKeys.PAYMENT_ORGANISATION_BIC),
            "bank_name": parameter(ParameterKeys.PAYMENT_ORGANISATION_BANK_NAME),
            "creditor_identifier": parameter(ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER),
        }

    @classmethod
    def _build_member(cls, invoice: Invoice, cache: dict) -> dict:
        member = invoice.member
        return {
            "name": f"{member.first_name} {member.last_name}".strip(),
            "first_name": member.first_name or "",
            "street": member.street or "",
            "street_2": member.street_2 or "",
            "postcode": member.postcode or "",
            "city": member.city or "",
            "member_number": "" if member.member_no is None else str(member.member_no),
            "email": member.email or "",
            "iban": member.iban or "",
            # BT-89 needs the SEPA mandate reference of the member, the ZUGFeRD gate checks it.
            "mandate_reference": InvoiceSettingsValidator.get_mandate_reference(
                member=member, cache=cache
            ),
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

    @classmethod
    def _uses_minimal_pdf_kind(cls, cache: dict) -> bool:
        return (
            get_parameter_value(key=ParameterKeys.INVOICE_PDF_KIND, cache=cache)
            == INVOICE_PDF_KIND_MINIMAL
        )

    @classmethod
    def _build_pdf_options(cls, cache: dict) -> dict:
        """Return the PDF options for the minimal kind."""
        if not cls._uses_minimal_pdf_kind(cache=cache):
            return {}
        return {
            "optimize_images": True,
            "jpeg_quality": MINIMAL_JPEG_QUALITY,
        }

    @classmethod
    def _build_buyer_reference(cls, invoice: Invoice, cache: dict) -> str:
        """BT-10, only when its parameter enables it (EN 16931 has it optional)."""
        if not get_parameter_value(
            key=ParameterKeys.INVOICE_BUYER_REFERENCE_ENABLED, cache=cache
        ):
            return ""
        pattern = (
            get_parameter_value(key=ParameterKeys.INVOICE_BUYER_REFERENCE, cache=cache)
            or ""
        )
        member_number = (
            "" if invoice.member.member_no is None else str(invoice.member.member_no)
        )
        return (
            pattern.replace("{mitgliedsnummer}", member_number)
            .replace("{rechnungsnummer}", invoice.number or "")
            .strip()
        )
