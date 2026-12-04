"""Builds the two metadata documents a Factur-X/ZUGFeRD PDF/A-3 needs.

WeasyPrint embeds them, it does not create them:

* ``factur-x.xml`` — the machine readable invoice (UN/CEFACT CrossIndustryInvoice, profile
  EN 16931). This is what accounting software reads instead of running OCR.
* the XMP packet — it declares the file as PDF/A-3 *and* as Factur-X and repeats the conformance
  level and the name of the embedded XML. Both parts must live in **one** packet: the PDF/A
  identification (``pdfaid:``) and the Factur-X extension schema (``fx:``).

Both are assembled from the frozen invoice snapshot (:class:`~tapir.invoice.models.InvoiceItem`),
never from the live payments, so the XML and the printed invoice cannot drift apart.

Five things the standard requires and that cost an iteration with the Mustang validator:

* the line items come **first** inside ``SupplyChainTradeTransaction``, before
  ``ApplicableHeaderTradeAgreement`` (the CII sequence is fixed, otherwise the schema rejects it),
* a **negative position** may not be a line item: BR-27 forbids a negative Item net price (BT-146).
  It becomes a document level allowance (BG-20) with the positive amount, so the amount stays on
  the document and the totals do not change (see ``_split_items``),
* most date times are ``udt:DateTimeString``, but the date of the preceding invoice (BT-25) is a
  ``qdt:FormattedDateTimeType`` and needs ``qdt:DateTimeString`` - the schema rejects the wrong one
  with ``cvc-complex-type.2.4.a``, and only a credit note ever writes that element,
* empty elements must be omitted instead of emitted with an empty string (PEPPOL-EN16931-R008),
* the XMP packet must not carry an XML declaration, and it must declare ``pdfaid:part`` and
  ``pdfaid:conformance``, otherwise the file is not recognised as PDF/A-3 at all.

The seller VAT id (``INVOICE_VAT_ID``) is mandatory for EN 16931 (BR-CO-26, BR-S-02); the renderer
refuses to build the ZUGFeRD file without it.
"""

import logging
from decimal import Decimal

from lxml import etree

from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_TAX_CATEGORY_EXEMPT,
    INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
    INVOICE_TAX_CATEGORY_STANDARD,
    INVOICE_TAX_CATEGORY_ZERO_RATED,
    VATEX_EU_O,
)
from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_item_quantity import InvoiceItemQuantityService

logger = logging.getLogger(__name__)

FACTUR_X_FILE_NAME = "factur-x.xml"
CONFORMANCE_LEVEL = "EN 16931"
FACTUR_X_VERSION = "1.0"
INVOICE_TYPE_CODE = "380"
CREDIT_NOTE_TYPE_CODE = "381"
CURRENCY = "EUR"
UNIT_CODE_PIECE = "C62"
UNIT_CODE_MONTH = "MON"
TAX_TYPE_CODE_VAT = "VAT"
TAX_CATEGORY_STANDARD = INVOICE_TAX_CATEGORY_STANDARD
TAX_CATEGORY_ZERO = INVOICE_TAX_CATEGORY_ZERO_RATED
TAX_CATEGORY_EXEMPT = INVOICE_TAX_CATEGORY_EXEMPT
TAX_CATEGORY_OUT_OF_SCOPE = INVOICE_TAX_CATEGORY_OUT_OF_SCOPE
PAYMENT_MEANS_TYPE_DIRECT_DEBIT = "59"
GUIDELINE_EN16931 = "urn:cen.eu:en16931:2017"
COUNTRY_CODE = "DE"
PDF_A_PART = "3"
PDF_A_CONFORMANCE = "B"
XML_LANG_ATTRIBUTE = "{http://www.w3.org/XML/1998/namespace}lang"
RDF_ABOUT_ATTRIBUTE = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about"
RDF_PARSE_TYPE_ATTRIBUTE = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}parseType"

RDF_LI = "rdf:li"
RAM_ID = "ram:ID"
RAM_TYPE_CODE = "ram:TypeCode"
RAM_NAME = "ram:Name"
RAM_CATEGORY_CODE = "ram:CategoryCode"
RAM_RATE_APPLICABLE_PERCENT = "ram:RateApplicablePercent"
RAM_SPECIFIED_TAX_REGISTRATION = "ram:SpecifiedTaxRegistration"
NAMESPACES = {
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
    "qdt": "urn:un:unece:uncefact:data:standard:QualifiedDataType:100",
    "xsi": "http://www.w3.org/2001/XMLSchema-instance",
}
RDF_NAMESPACES = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "dc": "http://purl.org/dc/elements/1.1/",
    "pdf": "http://ns.adobe.com/pdf/1.3/",
    "pdfaid": "http://www.aiim.org/pdfa/ns/id/",
    "fx": "urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#",
    "pdfaExtension": "http://www.aiim.org/pdfa/ns/extension/",
    "pdfaSchema": "http://www.aiim.org/pdfa/ns/schema#",
    "pdfaProperty": "http://www.aiim.org/pdfa/ns/property#",
}
RDF_PROPERTIES = [
    ("DocumentFileName", "Text", "external", "name of the embedded XML invoice file"),
    ("DocumentType", "Text", "external", "INVOICE"),
    ("Version", "Text", "external", "The actual version of the Factur-X XML schema"),
    (
        "ConformanceLevel",
        "Text",
        "external",
        "The conformance level of the embedded Factur-X data",
    ),
]


class ZugferdMetadataBuilder:
    @classmethod
    def build_factur_x_xml(cls, invoice: Invoice, context: dict) -> bytes:
        root = etree.Element(
            "{%s}CrossIndustryInvoice" % NAMESPACES["rsm"], nsmap=NAMESPACES
        )
        cls._add_document_context(root)
        cls._add_exchanged_document(root, invoice=invoice, context=context)

        transaction = cls._sub_element(root, "rsm:SupplyChainTradeTransaction")
        # CII fixes this sequence: all line items, then agreement, delivery, settlement.
        lines, allowances = cls._split_items(invoice=invoice, items=context["items"])
        categories = {item["tax_category"] for item in context["items"]}
        if INVOICE_TAX_CATEGORY_OUT_OF_SCOPE in categories and len(categories) > 1:
            raise TapirImproperlyConfigured(
                "A ZUGFeRD invoice must not mix category O with another VAT category "
                "(BR-O-11/12)."
            )
        for line_id, item in enumerate(lines, start=1):
            cls._add_line_item(transaction, line_id=line_id, item=item)
        cls._add_header_agreement(transaction, context=context)
        cls._add_header_delivery(transaction, invoice=invoice)
        cls._add_header_settlement(
            transaction, context=context, lines=lines, allowances=allowances
        )

        return etree.tostring(root, xml_declaration=True, encoding="UTF-8")

    @classmethod
    def build_rdf_metadata(cls, context: dict) -> bytes:
        """One XMP packet with the PDF/A identification, the Factur-X block and the doc metadata."""
        root = etree.Element("{%s}RDF" % RDF_NAMESPACES["rdf"], nsmap=RDF_NAMESPACES)

        pdfa_description = cls._description(root)
        cls._text(pdfa_description, "pdfaid:part", PDF_A_PART, required=True)
        cls._text(
            pdfa_description, "pdfaid:conformance", PDF_A_CONFORMANCE, required=True
        )

        factur_x_description = cls._description(root)
        cls._text(
            factur_x_description,
            "fx:ConformanceLevel",
            CONFORMANCE_LEVEL,
            required=True,
        )
        cls._text(
            factur_x_description,
            "fx:DocumentFileName",
            FACTUR_X_FILE_NAME,
            required=True,
        )
        cls._text(factur_x_description, "fx:DocumentType", "INVOICE", required=True)
        cls._text(factur_x_description, "fx:Version", FACTUR_X_VERSION, required=True)

        cls._add_document_metadata(root, context=context)
        cls._add_extension_schema(root)

        # No XML declaration: the packet is embedded into the PDF metadata stream, where a
        # processing instruction is not allowed.
        return etree.tostring(root, xml_declaration=False, encoding="UTF-8")

    @classmethod
    def _add_document_metadata(cls, root, context: dict) -> None:
        """Mirror the PDF info dictionary; PDF/A requires the two to be equivalent."""
        description = cls._description(root)

        title_item = cls._sub_element(
            cls._sub_element(cls._sub_element(description, "dc:title"), "rdf:Alt"),
            RDF_LI,
        )
        title_item.set(XML_LANG_ATTRIBUTE, "x-default")
        title_item.text = context["pdf_title"]

        cls._text(description, "pdf:Producer", context["producer"], required=True)

    @classmethod
    def _add_extension_schema(cls, root) -> None:
        description = cls._description(root)
        bag = cls._sub_element(
            cls._sub_element(description, "pdfaExtension:schemas"), "rdf:Bag"
        )
        schema_item = cls._sub_element(bag, RDF_LI)
        schema_item.set(RDF_PARSE_TYPE_ATTRIBUTE, "Resource")
        cls._text(
            schema_item,
            "pdfaSchema:schema",
            "Factur-X PDFA Extension Schema",
            required=True,
        )
        cls._text(
            schema_item,
            "pdfaSchema:namespaceURI",
            "urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#",
            required=True,
        )
        cls._text(schema_item, "pdfaSchema:prefix", "fx", required=True)

        sequence = cls._sub_element(
            cls._sub_element(schema_item, "pdfaSchema:property"), "rdf:Seq"
        )
        for name, value_type, category, property_description in RDF_PROPERTIES:
            property_item = cls._sub_element(sequence, RDF_LI)
            property_item.set(RDF_PARSE_TYPE_ATTRIBUTE, "Resource")
            cls._text(property_item, "pdfaProperty:name", name, required=True)
            cls._text(
                property_item, "pdfaProperty:valueType", value_type, required=True
            )
            cls._text(property_item, "pdfaProperty:category", category, required=True)
            cls._text(
                property_item,
                "pdfaProperty:description",
                property_description,
                required=True,
            )

    @classmethod
    def _description(cls, root) -> etree.Element:
        description = cls._sub_element(root, "rdf:Description")
        description.set(RDF_ABOUT_ATTRIBUTE, "")
        return description

    @classmethod
    def _add_document_context(cls, root) -> None:
        context = cls._sub_element(root, "rsm:ExchangedDocumentContext")
        cls._text(
            cls._sub_element(
                context, "ram:BusinessProcessSpecifiedDocumentContextParameter"
            ),
            RAM_ID,
            "A1",
            required=True,
        )
        cls._text(
            cls._sub_element(context, "ram:GuidelineSpecifiedDocumentContextParameter"),
            RAM_ID,
            GUIDELINE_EN16931,
            required=True,
        )

    @classmethod
    def _add_exchanged_document(cls, root, invoice: Invoice, context: dict) -> None:
        document = cls._sub_element(root, "rsm:ExchangedDocument")
        cls._text(document, RAM_ID, invoice.number or "", required=True)
        type_code = (
            CREDIT_NOTE_TYPE_CODE
            if invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
            else INVOICE_TYPE_CODE
        )
        cls._text(document, RAM_TYPE_CODE, type_code, required=True)
        date_time_string = cls._sub_element(
            cls._sub_element(document, "ram:IssueDateTime"), "udt:DateTimeString"
        )
        date_time_string.set("format", "102")
        date_time_string.text = invoice.invoice_date.strftime("%Y%m%d")
        if context.get("tax_note"):
            cls._text(
                cls._sub_element(document, "ram:IncludedNote"),
                "ram:Content",
                context["tax_note"],
                required=True,
            )

    @classmethod
    def _add_header_agreement(cls, transaction, context: dict) -> None:
        agreement = cls._sub_element(transaction, "ram:ApplicableHeaderTradeAgreement")

        # BT-10 is optional in EN 16931, so it is only written when the parameter enables it.
        if context["buyer_reference"]:
            cls._text(
                agreement,
                "ram:BuyerReference",
                context["buyer_reference"],
                required=True,
            )

        seller = cls._sub_element(agreement, "ram:SellerTradeParty")
        if (
            context.get("is_out_of_scope_document", False)
            or context.get("is_section_19_document", False)
            or not context["company"]["vat_id"]
        ) and context["company"]["tax_number"]:
            # BR-CO-26 needs a seller identifier (BT-29), a legal registration identifier
            # (BT-30) or a VAT identifier (BT-31). An out-of-scope invoice has no VAT id, so the
            # tax number doubles as the local seller identifier.
            cls._text(
                seller,
                RAM_ID,
                context["company"]["tax_number"],
                required=True,
            )
        cls._text(seller, RAM_NAME, context["company"]["name"], required=True)
        cls._add_contact(seller, context=context)
        # CII fixes the child order of a trade party: contact, address, electronic address, tax
        # registration — the other order is rejected by the schema.
        cls._add_address(seller, data=context["company"])
        cls._add_electronic_address(seller, address=context["company"]["email"])
        cls._add_seller_tax_registration(seller, context=context)

        buyer = cls._sub_element(agreement, "ram:BuyerTradeParty")
        cls._text(buyer, RAM_NAME, context["member"]["name"], required=True)
        if context["member"]["member_number"]:
            legal_id = cls._text(
                cls._sub_element(buyer, "ram:SpecifiedLegalOrganization"),
                RAM_ID,
                context["member"]["member_number"],
                required=True,
            )
            legal_id.set("schemeID", "0002")
        cls._add_address(buyer, data=context["member"])
        cls._add_electronic_address(buyer, address=context["member"]["email"])

    @classmethod
    def _add_seller_tax_registration(cls, seller, context: dict) -> None:
        company = context["company"]
        if context.get("is_out_of_scope_document", False) or context.get(
            "is_section_19_document", False
        ):
            if company["tax_number"]:
                registration_id = cls._text(
                    cls._sub_element(seller, RAM_SPECIFIED_TAX_REGISTRATION),
                    RAM_ID,
                    company["tax_number"],
                    required=True,
                )
                registration_id.set("schemeID", "FC")
            return
        if company["vat_id"]:
            registration_id = cls._text(
                cls._sub_element(seller, RAM_SPECIFIED_TAX_REGISTRATION),
                RAM_ID,
                company["vat_id"],
                required=True,
            )
            registration_id.set("schemeID", "VA")
        elif company["tax_number"]:
            registration_id = cls._text(
                cls._sub_element(seller, RAM_SPECIFIED_TAX_REGISTRATION),
                RAM_ID,
                company["tax_number"],
                required=True,
            )
            registration_id.set("schemeID", "FC")

    @classmethod
    def _add_header_settlement(
        cls, transaction, context: dict, lines: list[dict], allowances: list[dict]
    ) -> None:
        settlement = cls._sub_element(
            transaction, "ram:ApplicableHeaderTradeSettlement"
        )
        # BT-90 sits directly under the settlement; the direct debit needs it (BR-DE-30).
        cls._text(
            settlement,
            "ram:CreditorReferenceID",
            context["company"]["creditor_identifier"],
            required=True,
        )
        cls._text(settlement, "ram:InvoiceCurrencyCode", CURRENCY, required=True)
        cls._add_payment_means(settlement, context=context)

        for tax_group in context["tax_groups"]:
            cls._add_trade_tax(settlement, tax_group)

        cls._add_billing_period(settlement, context=context)

        # BG-20: the negative positions, each as an allowance with its positive amount. The CII
        # sequence puts the allowances before the payment terms and the summation.
        for allowance in allowances:
            cls._add_allowance_charge(settlement, allowance=allowance)

        cls._add_payment_terms(settlement, context=context)
        cls._add_monetary_summation(
            settlement=settlement, lines=lines, allowances=allowances, context=context
        )
        cls._add_reference_invoice(settlement=settlement, context=context)

    @classmethod
    def _add_trade_tax(cls, settlement, tax_group: dict) -> None:
        tax = cls._sub_element(settlement, "ram:ApplicableTradeTax")
        cls._decimal(tax, "ram:CalculatedAmount", tax_group["tax"], required=True)
        cls._text(tax, RAM_TYPE_CODE, TAX_TYPE_CODE_VAT, required=True)
        category = tax_group["tax_category"]
        if category == TAX_CATEGORY_EXEMPT:
            if not tax_group["reason"] and not tax_group["reason_code"]:
                raise TapirImproperlyConfigured(
                    "Category E needs an exemption reason (BT-120/121)."
                )
            if tax_group["reason"]:
                cls._text(tax, "ram:ExemptionReason", tax_group["reason"])
        elif category == TAX_CATEGORY_OUT_OF_SCOPE and tax_group["reason"]:
            cls._text(tax, "ram:ExemptionReason", tax_group["reason"])
        cls._decimal(tax, "ram:BasisAmount", tax_group["net"], required=True)
        cls._text(tax, RAM_CATEGORY_CODE, category, required=True)
        if category == TAX_CATEGORY_EXEMPT and tax_group["reason_code"]:
            cls._text(tax, "ram:ExemptionReasonCode", tax_group["reason_code"])
        elif category == TAX_CATEGORY_OUT_OF_SCOPE:
            cls._text(tax, "ram:ExemptionReasonCode", VATEX_EU_O)
        if category != TAX_CATEGORY_OUT_OF_SCOPE:
            cls._text(
                tax,
                RAM_RATE_APPLICABLE_PERCENT,
                f"{tax_group['tax_rate']:.2f}",
                required=True,
            )

    @classmethod
    def _add_monetary_summation(
        cls, settlement, lines: list[dict], allowances: list[dict], context: dict
    ) -> None:
        line_total = sum((item["amount_net"] for item in lines), start=Decimal(0))
        allowance_total = sum(
            (-item["amount_net"] for item in allowances), start=Decimal(0)
        )

        summation = cls._sub_element(
            settlement, "ram:SpecifiedTradeSettlementHeaderMonetarySummation"
        )
        cls._decimal(summation, "ram:LineTotalAmount", line_total, required=True)
        if allowance_total != 0:
            cls._decimal(
                summation, "ram:AllowanceTotalAmount", allowance_total, required=True
            )
        # BR-CO-13: the tax basis is the line total minus the allowances. Without a negative
        # position that is the sum of the line amounts, exactly as it was before.
        cls._decimal(
            summation,
            "ram:TaxBasisTotalAmount",
            line_total - allowance_total,
            required=True,
        )
        tax_total = cls._decimal(
            summation, "ram:TaxTotalAmount", context["totals"]["tax"], required=True
        )
        tax_total.set("currencyID", CURRENCY)
        cls._decimal(
            summation, "ram:GrandTotalAmount", context["totals"]["gross"], required=True
        )
        cls._decimal(
            summation, "ram:DuePayableAmount", context["totals"]["gross"], required=True
        )

    @classmethod
    def _add_reference_invoice(cls, settlement, context: dict) -> None:
        # BT-25 (preceding invoice): a credit note corrects the invoice it references. The CII
        # sequence puts InvoiceReferencedDocument after the monetary summation.
        reference_invoice = context.get("reference_invoice")
        if reference_invoice is None:
            return
        referenced = cls._sub_element(settlement, "ram:InvoiceReferencedDocument")
        cls._text(
            referenced,
            "ram:IssuerAssignedID",
            reference_invoice.number or "",
            required=True,
        )
        # BT-25 is a FormattedDateTimeType, unlike the other date times in the document.
        cls._add_date_time(
            referenced,
            "ram:FormattedIssueDateTime",
            reference_invoice.invoice_date,
            string_prefix="qdt",
        )

    @classmethod
    def _split_items(
        cls, invoice: Invoice, items: list[dict]
    ) -> tuple[list[dict], list[dict]]:
        """The line items and the document level allowances of the negative positions.

        EN 16931 forbids a negative Item net price (BR-27), so a negative position - a reduced
        solidarity contribution is what produced this - may not be a line. It becomes a document
        level allowance (BG-20) with the absolute amount, which keeps the amount on the document:
        ``BT-109 = BT-106 - BT-107`` is the same sum as the signed line total was.

        A document needs at least one line (BR-16). When every position is negative a zero line is
        written so the document stays valid; such a period is really a credit note, hence the
        warning.
        """
        lines = [item for item in items if item["amount_net"] >= 0]
        allowances = [item for item in items if item["amount_net"] < 0]
        if allowances and not lines:
            logger.warning(
                "Invoice %s has only negative positions; a zero line is written because an "
                "invoice needs at least one line (BR-16). Such a period is really a credit note.",
                invoice.number,
            )
            lines = [cls._build_zero_line(item=allowances[0])]
        return lines, allowances

    @staticmethod
    def _build_zero_line(item: dict) -> dict:
        """The line BR-16 needs when every position is negative; it carries no amount."""
        return {
            **item,
            "quantity": Decimal("1.00"),
            "unit_price_net": Decimal("0.00"),
            "unit_price_gross": Decimal("0.00"),
            "amount_net": Decimal("0.00"),
            "amount_gross": Decimal("0.00"),
        }

    @classmethod
    def _add_allowance_charge(cls, settlement, allowance: dict) -> None:
        """BG-20: a negative position as a document level allowance with a positive amount."""
        allowance_charge = cls._sub_element(
            settlement, "ram:SpecifiedTradeAllowanceCharge"
        )
        indicator = cls._sub_element(
            cls._sub_element(allowance_charge, "ram:ChargeIndicator"), "udt:Indicator"
        )
        indicator.text = "false"
        cls._decimal(
            allowance_charge,
            "ram:ActualAmount",
            abs(allowance["amount_net"]),
            required=True,
        )
        cls._text(allowance_charge, "ram:Reason", allowance["description"])
        tax = cls._sub_element(allowance_charge, "ram:CategoryTradeTax")
        cls._text(tax, RAM_TYPE_CODE, TAX_TYPE_CODE_VAT, required=True)
        category = allowance["tax_category"]
        cls._text(tax, RAM_CATEGORY_CODE, category, required=True)
        if category != TAX_CATEGORY_OUT_OF_SCOPE:
            cls._text(
                tax,
                RAM_RATE_APPLICABLE_PERCENT,
                f"{allowance['tax_rate']:.2f}",
                required=True,
            )

    @classmethod
    def _add_electronic_address(cls, party, address: str) -> None:
        """PEPPOL-EN16931-R020/R010: the electronic address of a party."""
        if not address:
            return
        uri_id = cls._text(
            cls._sub_element(party, "ram:URIUniversalCommunication"),
            "ram:URIID",
            address,
            required=True,
        )
        uri_id.set("schemeID", "EM")

    @classmethod
    def _add_contact(cls, party, context: dict) -> None:
        """BG-6 / BR-DE-2: the seller needs a contact person."""
        company = context["company"]
        if not company["contact_name"]:
            return
        contact = cls._sub_element(party, "ram:DefinedTradeContact")
        cls._text(contact, "ram:PersonName", company["contact_name"], required=True)
        if company["contact_phone"]:
            cls._text(
                cls._sub_element(contact, "ram:TelephoneUniversalCommunication"),
                "ram:CompleteNumber",
                company["contact_phone"],
                required=True,
            )
        if company["contact_email"]:
            cls._text(
                cls._sub_element(contact, "ram:EmailURIUniversalCommunication"),
                "ram:URIID",
                company["contact_email"],
                required=True,
            )

    @classmethod
    def _add_payment_terms(cls, settlement, context: dict) -> None:
        """BT-89: without the mandate reference the direct debit cannot be pre-notified."""
        mandate_reference = context["member"]["mandate_reference"]
        if not mandate_reference:
            return
        cls._text(
            cls._sub_element(settlement, "ram:SpecifiedTradePaymentTerms"),
            "ram:DirectDebitMandateID",
            mandate_reference,
            required=True,
        )

    @classmethod
    def _add_payment_means(cls, settlement, context: dict) -> None:
        payment_means = cls._sub_element(
            settlement, "ram:SpecifiedTradeSettlementPaymentMeans"
        )
        cls._text(
            payment_means,
            RAM_TYPE_CODE,
            PAYMENT_MEANS_TYPE_DIRECT_DEBIT,
            required=True,
        )
        if context["member"]["iban"]:
            cls._text(
                cls._sub_element(payment_means, "ram:PayerPartyDebtorFinancialAccount"),
                "ram:IBANID",
                context["member"]["iban"],
                required=True,
            )

    @classmethod
    def _add_header_delivery(cls, transaction, invoice: Invoice) -> None:
        delivery = cls._sub_element(transaction, "ram:ApplicableHeaderTradeDelivery")
        # An empty element is a PEPPOL-EN16931-R008 warning, and BR-DE-TMP-32 asks for a delivery
        # or billing period date anyway.
        cls._add_date_time(
            cls._sub_element(delivery, "ram:ActualDeliverySupplyChainEvent"),
            "ram:OccurrenceDateTime",
            invoice.period_end,
        )

    @classmethod
    def _add_billing_period(cls, settlement, context: dict) -> None:
        invoice = context["invoice"]
        period = cls._sub_element(settlement, "ram:BillingSpecifiedPeriod")
        cls._add_date_time(period, "ram:StartDateTime", invoice.period_start)
        cls._add_date_time(period, "ram:EndDateTime", invoice.period_end)

    @classmethod
    def _add_date_time(
        cls, parent, qualified_name: str, value, string_prefix: str = "udt"
    ) -> None:
        # Issue date, actual delivery date and the billing period use udt:DateTimeString; the
        # preceding invoice date (BT-25) is the exception and needs qdt:DateTimeString.
        date_time_string = cls._sub_element(
            cls._sub_element(parent, qualified_name), f"{string_prefix}:DateTimeString"
        )
        date_time_string.set("format", "102")
        date_time_string.text = value.strftime("%Y%m%d")

    @classmethod
    def _add_line_item(cls, transaction, line_id: int, item: dict) -> None:
        line = cls._sub_element(transaction, "ram:IncludedSupplyChainTradeLineItem")

        cls._text(
            cls._sub_element(line, "ram:AssociatedDocumentLineDocument"),
            "ram:LineID",
            str(line_id),
            required=True,
        )
        cls._text(
            cls._sub_element(line, "ram:SpecifiedTradeProduct"),
            RAM_NAME,
            item["description"],
            required=True,
        )
        cls._decimal(
            cls._sub_element(
                cls._sub_element(line, "ram:SpecifiedLineTradeAgreement"),
                "ram:NetPriceProductTradePrice",
            ),
            "ram:ChargeAmount",
            item["unit_price_net"],
            required=True,
        )
        quantity = cls._decimal(
            cls._sub_element(line, "ram:SpecifiedLineTradeDelivery"),
            "ram:BilledQuantity",
            item["quantity"],
            required=True,
        )
        quantity.set("unitCode", cls._get_unit_code(item["kind"]))

        line_settlement = cls._sub_element(line, "ram:SpecifiedLineTradeSettlement")
        tax = cls._sub_element(line_settlement, "ram:ApplicableTradeTax")
        cls._text(tax, RAM_TYPE_CODE, TAX_TYPE_CODE_VAT, required=True)
        category = item["tax_category"]
        cls._text(tax, RAM_CATEGORY_CODE, category, required=True)
        if category != TAX_CATEGORY_OUT_OF_SCOPE:
            cls._text(
                tax,
                RAM_RATE_APPLICABLE_PERCENT,
                f"{item['tax_rate']:.2f}",
                required=True,
            )
        cls._decimal(
            cls._sub_element(
                line_settlement, "ram:SpecifiedTradeSettlementLineMonetarySummation"
            ),
            "ram:LineTotalAmount",
            item["amount_net"],
            required=True,
        )

    @classmethod
    def _get_unit_code(cls, kind: str) -> str:
        """MON for the positions whose quantity is a number of months, C62 for everything else."""
        return (
            UNIT_CODE_MONTH
            if kind in InvoiceItemQuantityService.MONTH_BASED_ITEM_KINDS
            else UNIT_CODE_PIECE
        )

    @classmethod
    def _add_address(cls, party, data: dict) -> None:
        values = {
            "ram:PostcodeCode": data.get("postcode", ""),
            "ram:LineOne": data.get("street", ""),
            "ram:CityName": data.get("city", ""),
        }
        values = {key: value for key, value in values.items() if value}
        if not values:
            return
        address = cls._sub_element(party, "ram:PostalTradeAddress")
        for qualified_name, value in values.items():
            cls._text(address, qualified_name, value, required=True)
        cls._text(
            address,
            "ram:CountryID",
            data.get("country_code", COUNTRY_CODE),
            required=True,
        )

    @classmethod
    def _sub_element(cls, parent, qualified_name: str) -> etree.Element:
        return etree.SubElement(parent, cls._qualified(qualified_name))

    @classmethod
    def _text(cls, parent, qualified_name: str, value, required: bool = False):
        if value is None or not str(value).strip():
            if required:
                logger.warning(
                    "Omitting empty required e-invoice field %s", qualified_name
                )
            return None
        element = cls._sub_element(parent, qualified_name)
        element.text = str(value)
        return element

    @classmethod
    def _decimal(cls, parent, qualified_name: str, value, required: bool = False):
        if not required and value is None:
            return None
        element = cls._sub_element(parent, qualified_name)
        element.text = f"{value:.2f}"
        return element

    @classmethod
    def _qualified(cls, qualified_name: str) -> str:
        prefix, _, local_name = qualified_name.partition(":")
        namespace = {**NAMESPACES, **RDF_NAMESPACES}[prefix]
        return f"{{{namespace}}}{local_name}"
