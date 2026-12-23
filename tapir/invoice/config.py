INVOICE_PURPOSE_PRODUCT_CONTRACTS = "product_contracts"
# The out-of-scope products of a member. A document with category O must not contain any
# taxable position, so these products get their own invoice next to the taxable products.
INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE = "product_contracts_out_of_scope"
# Recurring association membership fee. The membership types are out of scope (O), so this is
# always its own invoice while the invoice feature is on.
INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP = "association_membership"
# Coop shares are one-time capital contributions and always get their own invoice.
INVOICE_PURPOSE_COOP_SHARES = "coop_shares"
# The part of a solidarity contribution billed while the member has no product contract. It is
# out of scope (O), so it cannot share a document with a taxable invoice.
INVOICE_PURPOSE_SOLIDARITY_WITHOUT_PRODUCT = "solidarity_without_product"
INVOICE_PURPOSE_CREDITS = "credits"
OPTIONS_INVOICE_PURPOSE = [
    (INVOICE_PURPOSE_PRODUCT_CONTRACTS, "Produktverträge und laufende Beiträge"),
    (
        INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
        "Produktverträge (nicht steuerbar)",
    ),
    (INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP, "Vereinsbeiträge"),
    (INVOICE_PURPOSE_COOP_SHARES, "Genossenschaftsanteile"),
    (
        INVOICE_PURPOSE_SOLIDARITY_WITHOUT_PRODUCT,
        "Solidarbeitrag ohne Produktvertrag",
    ),
    (INVOICE_PURPOSE_CREDITS, "Rechnungsgutschriften"),
]
INVOICE_TAX_REGIME_STANDARD = "STANDARD"
INVOICE_TAX_REGIME_SECTION_24 = "SECTION_24"
INVOICE_TAX_REGIME_SECTION_19 = "SECTION_19"
OPTIONS_INVOICE_TAX_REGIME = [
    (INVOICE_TAX_REGIME_STANDARD, "Regelbesteuerung (§ 12 UStG, 7 %/19 %)"),
    (
        INVOICE_TAX_REGIME_SECTION_24,
        "Durchschnittssätze (§ 24 UStG, 7,8 %/5,5 %/19 %)",
    ),
    (
        INVOICE_TAX_REGIME_SECTION_19,
        "Kleinunternehmer (§ 19 UStG, E / 0 %)",
    ),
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

# How the delivery charge is taxed. FOLLOW_PRODUCTS follows the products: the highest rate
# of the member's taxable product contracts (O when all contracts are O, E in the § 19 regime).
# TAX_RATE and O make the delivery charge independent of the products, like a product type.
DELIVERY_CHARGE_TAX_CATEGORY_FOLLOW_PRODUCTS = "FOLLOW_PRODUCTS"
DELIVERY_CHARGE_TAX_CATEGORY_TAX_RATE = "TAX_RATE"
DELIVERY_CHARGE_TAX_CATEGORY_OUT_OF_SCOPE = "O"
OPTIONS_DELIVERY_CHARGE_TAX_CATEGORY = [
    (DELIVERY_CHARGE_TAX_CATEGORY_FOLLOW_PRODUCTS, "Wie die Produkte"),
    (DELIVERY_CHARGE_TAX_CATEGORY_TAX_RATE, "S – steuerpflichtig"),
    (DELIVERY_CHARGE_TAX_CATEGORY_OUT_OF_SCOPE, "O – nicht steuerbar"),
]
