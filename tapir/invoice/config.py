INVOICE_PURPOSE_PRODUCT_CONTRACTS = "product_contracts"
# Recurring association membership fee. Only used as its own purpose while the parameter
# INVOICE_ASSOCIATION_MEMBERSHIP_SEPARATE_INVOICE is on, otherwise it is billed with the contracts.
INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP = "association_membership"
# Coop shares are one-time capital contributions and always get their own invoice.
INVOICE_PURPOSE_COOP_SHARES = "coop_shares"
# The part of a solidarity contribution billed while the member has no product contract. It is
# out of scope (O), so it cannot share a document with a taxable invoice.
INVOICE_PURPOSE_SOLIDARITY_WITHOUT_PRODUCT = "solidarity_without_product"
INVOICE_PURPOSE_CREDITS = "credits"
OPTIONS_INVOICE_PURPOSE = [
    (INVOICE_PURPOSE_PRODUCT_CONTRACTS, "Produktverträge und laufende Beiträge"),
    (INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP, "Vereinsbeiträge"),
    (INVOICE_PURPOSE_COOP_SHARES, "Genossenschaftsanteile"),
    (
        INVOICE_PURPOSE_SOLIDARITY_WITHOUT_PRODUCT,
        "Solidarbeitrag ohne Produktvertrag",
    ),
    (INVOICE_PURPOSE_CREDITS, "Rechnungsgutschriften"),
]

# A document is either a regular invoice or a credit note (Rechnungsgutschrift). A credit note
# corrects an earlier invoice (references_invoice) and is rendered with its own title, texts and
# number range.
INVOICE_DOCUMENT_TYPE_INVOICE = "invoice"
INVOICE_DOCUMENT_TYPE_CREDIT_NOTE = "credit_note"
OPTIONS_INVOICE_DOCUMENT_TYPE = [
    (INVOICE_DOCUMENT_TYPE_INVOICE, "Rechnung"),
    (INVOICE_DOCUMENT_TYPE_CREDIT_NOTE, "Gutschrift"),
]
INVOICE_PDF_KIND_ZUGFERD = "zugferd"
INVOICE_PDF_KIND_MINIMAL = "minimal"


INVOICE_MAIL_RETRY_WINDOW_DAYS = 7


INVOICE_STATUS_DRAFT = "draft"
INVOICE_STATUS_CREATED = "created"
INVOICE_STATUS_SENT = "sent"
INVOICE_STATUS_CANCELLED = "cancelled"
OPTIONS_INVOICE_STATUS = [
    (INVOICE_STATUS_DRAFT, "Entwurf"),
    (INVOICE_STATUS_CREATED, "Erstellt"),
    (INVOICE_STATUS_SENT, "Versendet"),
    (INVOICE_STATUS_CANCELLED, "Storniert"),
]


# Classification of an invoice position (``InvoiceItem.kind``). Free text in the database, the
# values are only produced by the invoice builder.
INVOICE_ITEM_KIND_PRODUCT = "product"
INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION = "solidarity_contribution"
INVOICE_ITEM_KIND_DELIVERY_CHARGE = "delivery_charge"
INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP = "association_membership"
INVOICE_ITEM_KIND_COOP_SHARES = "coop_shares"
INVOICE_ITEM_KIND_CREDIT = "credit"

# EN 16931 VAT categories. ``S`` is standard rated (7 %/19 %), ``Z`` is zero rated (0 %
# taxable), ``E`` is exempt (§ 4 UStG, 0 % with an exemption reason) and ``O`` is not subject
# to VAT (no rate, exclusive on a document).
INVOICE_TAX_CATEGORY_STANDARD = "S"
INVOICE_TAX_CATEGORY_ZERO_RATED = "Z"
INVOICE_TAX_CATEGORY_EXEMPT = "E"
INVOICE_TAX_CATEGORY_OUT_OF_SCOPE = "O"
OPTIONS_INVOICE_TAX_CATEGORY = [
    (INVOICE_TAX_CATEGORY_STANDARD, "Regelsteuersatz"),
    (INVOICE_TAX_CATEGORY_ZERO_RATED, "Nullsatz"),
    (INVOICE_TAX_CATEGORY_EXEMPT, "Steuerfrei"),
    (INVOICE_TAX_CATEGORY_OUT_OF_SCOPE, "Nicht steuerbar"),
]
VATEX_EU_O = "VATEX-EU-O"
