# Invoices (Rechnungen)

The invoice feature turns the payments that already exist into invoices, renders them as PDF/A-3b
with embedded ZUGFeRD/Factur-X data, mails them to the members and gives the administration a list
to work with. Everything sits behind the parameter `wirgarten.invoice.enabled`: while it is off, the
pages and endpoints answer 404 and no invoices are generated.

German is the language of everything a member or an administrator sees (templates, parameters,
mails). Code, comments and this document are English, like the rest of the repository.

## Overview

The diagram follows one document through the feature: stored payments and credits become invoices
or credit notes, those are rendered as plain PDF and ZUGFeRD, and the documents reach the member
area, the mail and the administration. The times are the nightly order from the beat schedule (the
payout repair runs at 04:45); on the first of a month the invoice run also processes the previous day.

```mermaid
flowchart LR
    subgraph inputs["Stored data"]
        direction TB
        payments["Payments<br/>created at 23:59"]
        credits["Member credits<br/>joker at 04:00,<br/>overpayment, pickup refund, admin"]
        payouts["Payout payments<br/>negative Auszahlung<br/>missing ones repaired at 04:45"]
        credits --> payouts
    end

    subgraph generation["Invoice generation at 05:10"]
        direction TB
        builder["InvoiceBuilder<br/>snapshot of the stored payments"]
        numbers["InvoiceNumberService<br/>number pattern<br/>counter per year and document type"]
        invoice["Invoice<br/>document_type=invoice"]
        credit_note["Credit note<br/>document_type=credit_note<br/>references the corrected invoice"]
        builder --> numbers
        builder --> invoice
        builder --> credit_note
        credit_note -.->|BT-25| invoice
    end

    subgraph documents["Documents"]
        direction TB
        items["InvoiceItem<br/>snapshot of description, quantity,<br/>unit price, tax rate and amounts"]
        pdf["Plain PDF"]
        zugferd["ZUGFeRD PDF/A-3b<br/>factur-x.xml and XMP"]
        invoice --> items
        credit_note --> items
        invoice --> pdf
        invoice --> zugferd
        credit_note --> pdf
        credit_note --> zugferd
    end

    subgraph access["Access"]
        direction TB
        mail["Mail on the configured day<br/>and time, default 07:00<br/>signed download link, 30 days"]
        member["Member area<br/>/invoices/ and member detail card"]
        admin["Admin list<br/>/invoices/admin/<br/>send, re-render, edit (delete/cancel/reissue), export"]
        control["Payment control<br/>/invoices/admin/reconciliation/"]
    end

    subgraph sepa["SEPA export at 05:00"]
        direction TB
        sepa_xml["pain.008.001.08 direct debits<br/>pain.001.001.09 credit transfers"]
    end

    module_flag["INVOICE_MODULE_ENABLED (env)"]
    flag["INVOICE_ENABLED"]
    reconciliation_flag["INVOICE_RECONCILIATION_ENABLED"]
    settings["E-invoice settings<br/>VAT id, bank details, addresses"]

    payments --> builder
    payouts --> builder
    credits --> builder
    module_flag -.-> flag
    flag -.-> builder
    flag -.-> mail
    flag -.-> member
    flag -.-> admin
    flag -.-> control
    reconciliation_flag -.-> control
    settings -.-> zugferd

    invoice --> mail
    credit_note --> mail
    invoice --> member
    credit_note --> member
    invoice --> admin
    credit_note --> admin
    invoice --> control
    credit_note --> control
    payments --> control
    payouts --> control
    payments --> sepa_xml
    payouts --> sepa_xml
```

The diagram does not show a separate cancellation node: a cancelled document stays in the same
tables and views with `status=cancelled`, and a cancellation credit note is a regular credit note
that references the cancelled invoice.

## Where the code lives

| Piece                                    | Path                                                                                                                                 |
| ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Models, parameters                       | `tapir/invoice/models.py`, `tapir/invoice/config.py`                                                                                 |
| Numbering                                | `tapir/invoice/services/invoice_number_service.py`                                                                                   |
| Building invoices from payments          | `tapir/invoice/services/invoice_builder.py`                                                                                          |
| Tax resolution per position              | `tapir/invoice/services/invoice_tax_service.py`                                                                                      |
| Quantity and unit code of a position     | `tapir/invoice/services/invoice_item_quantity.py`                                                                                    |
| Membership fee waiver                    | `tapir/payments/services/month_payment_builder_association_membership.py`                                                            |
| Settings an e-invoice needs              | `tapir/invoice/services/invoice_settings_validator.py`                                                                               |
| PDF + ZUGFeRD                            | `tapir/invoice/services/invoice_pdf_renderer.py`, `zugferd_metadata_builder.py`                                                      |
| The "Rechnungen" card (incl. previews)   | `tapir/invoice/services/member_invoice_overview_service.py`                                                                          |
| Mail                                     | `tapir/invoice/services/invoice_mail_sender.py`, `invoice_mail_token_builder.py`                                                     |
| Download token                           | `tapir/invoice/services/invoice_download_token_service.py`                                                                           |
| Cron                                     | `tapir/invoice/tasks.py` + `CELERY_BEAT_SCHEDULE` in `tapir/settings/deployment.py`                                                  |
| Pages, API, actions                      | `tapir/invoice/views.py`, `urls.py`, `src_frontend/invoice/**`, `src_frontend/invoice_admin_list/**`                                 |
| Batch command                            | `tapir/invoice/management/commands/invoices.py`                                                                                      |
| Cancelling and cancellation credit notes | `tapir/invoice/services/invoice_cancellation_service.py`                                                                             |
| Payout repair                            | `tapir/payments/services/credit_payout_repair_service.py`, `management/commands/repair_credit_payouts.py`, `tapir/payments/tasks.py` |
| SEPA payment export                      | `tapir/payments/services/pain_008_xml_string_generator.py`, `pain_001_xml_string_generator.py`                                       |
| The combined payment list                | `tapir/payments/views.py`, `filters.py`, `services/payment_list_row_builder.py`, `src_frontend/payment_list/**`                      |
| Validation against a real validator      | `docker/mustang/**`, `tapir/invoice/tests/validation/**`                                                                             |

## Data model

```mermaid
erDiagram
    Member ||--o{ Invoice : "has (PROTECT)"
    Invoice ||--o{ InvoiceItem : "contains"
    Invoice ||--o| ExportedFile : "pdf_file"
    Invoice ||--o| ExportedFile : "zugferd_file"
    Payment }o--|| Member : "read-only source"
    InvoiceItem {
        string tax_category
        string tax_exemption_reason
        string tax_exemption_reason_code
    }
    Payment {
        string status
        date paid_on
    }
```

`InvoiceNumberSequence` is a plain counter, not a foreign key of `Invoice`: one row per year and
document type. `InvoiceNumberService` reserves the next counter value and renders `Invoice.number`
from a pattern, `wirgarten.invoice.number.prefix` for invoices and
`wirgarten.invoice.credit_note.number.prefix` for credit notes (defaults
`RE-{YEAR}-{MONTH}-{INVOICE_NUMBER}` and `GU-{YEAR}-{MONTH}-{INVOICE_NUMBER}`). `{YEAR}`, `{MONTH}`
and `{DAY}` come from the invoice date, `{INVOICE_NUMBER}` is mandatory and padded to
`INVOICE_NUMBER_ZERO_PAD_LENGTH` digits. The pattern is read when a number is assigned, so a change
applies to the next number; numbers already stored on a document never change.

`ExportedFile.file` is a `BinaryField`: the PDF bytes are stored as a blob in the database, not as
a filesystem path. An invoice that has not been rendered yet has both foreign keys `NULL`; the
first render writes the blob and links it through `pdf_file`/`zugferd_file`.

An invoice freezes what it was built from: description, quantity, unit price, tax rate and amounts
live in `InvoiceItem`, so a later payment rebuild cannot change an issued invoice. `Invoice.member`
is `PROTECT` on purpose - deleting a member with invoices fails, and the deletion commands remove the
invoices first.

### Quantity and unit price

`InvoiceItem.quantity` is the number of months a recurring position bills: the months the payment
range covers, a partially covered month counting by its days (half a February is 0,5). Product
contracts and the solidarity contribution are billed that way; one-off positions (coop shares, the
association membership fee, the delivery charge, credits) keep 1. The shares of a product type are
not part of the quantity - they live in the unit price: two shares over six months read as
`6 × 33,33 €`.

The unit price is derived from the amount (`amount_net / quantity`), never the other way around, so
the quantity can never change what an invoice bills. The unit price is rounded to two places, which
means `quantity × unit_price` can differ from the line total by a few cents. In the e-invoice the
position carries `unitCode="MON"` for the month-based kinds and `unitCode="C62"` for everything
else; `invoice_item_quantity.MONTH_BASED_ITEM_KINDS` is the single place that decides which is
which.

The quantity is a snapshot like the description: rebuilding payments does not change an existing
invoice. "Neu erstellen" only re-renders the PDF.

## Umsatzsteuer

The invoice stack has no single "VAT on/off" switch. Each position family has a category:

| Position                                            | Category / rate                      | Source                                                                                                                                                                                                                                                  | Default              |
| --------------------------------------------------- | ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------- |
| Product contract                                    | `TAX_RATE` or `O`                    | `ProductType.tax_category`; `TAX_RATE` uses the type's `TaxRate` (§ 12 UStG), `O` means no exchange of services (§ 1 Abs. 1 Nr. 1, § 2 Abs. 1 UStG)                                                                                                     | **TAX_RATE**         |
| Delivery charge                                     | `TAX_RATE`, `O` or `FOLLOW_PRODUCTS` | `INVOICE_DELIVERY_CHARGE_TAX_CATEGORY`; `TAX_RATE` uses `INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT`, `O` is out of scope, `FOLLOW_PRODUCTS` follows the products (all contracts `O` → `O`, § 19 → `E`, otherwise the highest rate of the contracts) | **FOLLOW_PRODUCTS**  |
| Coop shares                                         | `O`                                  | equity contribution; the parameter must stay `O`                                                                                                                                                                                                        | **O**                |
| Association membership                              | `O`                                  | `AssociationMembershipType.tax_category`; real membership fee (UStAE 1.4)                                                                                                                                                                               | **O**                |
| Solidarity contribution with a product contract     | follows the active products          | `O` when all contracts are `O`, `E` in the § 19 regime, otherwise the configured/highest rate                                                                                                                                                           | follows the products |
| Solidarity contribution without a product contract  | `O`, `E`, `S` + percent              | `INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY` and `..._TAX_RATE_PERCENT`; only `S` uses the percentage                                                                                                                                 | **O**                |
| Negative solidarity contribution with a contract    | follows the active products          | § 12/§ 17 UStG                                                                                                                                                                                                                                          | follows the products |
| Negative solidarity contribution without a contract | —                                    | not allowed; `TapirImproperlyConfigured`                                                                                                                                                                                                                | error                |

The product category is a property of the product type, not a global invoice switch: a catalog can
mix taxable food, out-of-scope products and a membership, and each document only carries the
positions that share its category.

### Steuerregime

`INVOICE_TAX_REGIME` selects how a taxable supply is rated:

| Value        | Meaning                                | Code behaviour                                                                                                                    |
| ------------ | -------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `STANDARD`   | Regelbesteuerung (§ 12 UStG, 7 %/19 %) | rate from `TaxRate`                                                                                                               |
| `SECTION_24` | Durchschnittssätze (§ 24 UStG)         | documents carry the § 24 note; no input tax deduction; the rate is not checked against a list                                     |
| `SECTION_19` | Kleinunternehmer (§ 19 UStG)           | taxable supplies become `E / 0 %` with `INVOICE_SECTION_19_EXEMPTION_REASON`; documents carry the § 19 note and no VAT identifier |

`Invoice.tax_regime` and `Invoice.tax_note` freeze the regime and the note at build time; a later
parameter change does not rewrite existing documents. `O` positions stay `O` in every regime.

Tax parameters are read when an invoice is built. `InvoiceItem.tax_category`, `tax_rate` and the
exemption reason are a snapshot; changing a parameter does not rewrite an existing invoice.
"Neu erstellen" only re-renders the PDF from the stored positions. The admin workflow to apply a
changed tax parameter follows in the cancellation/reissue layer.

### Steuerart und Anerkennung

A tax office recognition of the organization may cover **Körperschaftsteuer**
(§ 5 Abs. 1 Nr. 9 KStG), **Gewerbesteuer** (§ 3 Nr. 6 GewStG) and the statutes, **not
Umsatzsteuer**. Category O is a configured legal position: activities in the ideelle area are not
taxable because there is no exchange of services. The tax advisor confirms the classification;
`TAX_RATE` remains the alternative if the assessment changes.

### Categories and parameters

| Setting                                                            | Values                                 | Meaning                                                                                                  |
| ------------------------------------------------------------------ | -------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `ProductType.tax_category`                                         | `TAX_RATE`, `O`                        | category of the product contracts of this type                                                           |
| `AssociationMembershipType.tax_category`                           | `O`                                    | category of the membership fee (only `O` today)                                                          |
| `INVOICE_COOP_SHARES_TAX_CATEGORY`                                 | `O`                                    | coop shares; validation rejects anything else                                                            |
| `INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY`     | `O`, `E`, `S`                          | category of the solidarity contribution without a product contract                                       |
| `INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT` | 0–100                                  | percentage used only for category `S`                                                                    |
| `INVOICE_SOLIDARITY_CONTRIBUTION_TAX_PRODUCT_TYPE`                 | product type id or empty               | product type whose rate the solidarity contribution uses; empty = highest rate of the member's contracts |
| `INVOICE_DELIVERY_CHARGE_TAX_CATEGORY`                             | `FOLLOW_PRODUCTS`, `TAX_RATE`, `O`     | category of the delivery charge                                                                          |
| `INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT`                         | 0–100                                  | percentage used only for delivery charge category `TAX_RATE`                                             |
| `INVOICE_TAX_REGIME`                                               | `STANDARD`, `SECTION_24`, `SECTION_19` | rating of taxable supplies                                                                               |
| `INVOICE_TAX_EXEMPTION_REASON`                                     | text                                   | BT-120 for category `E` after § 4 UStG                                                                   |
| `INVOICE_TAX_EXEMPTION_REASON_CODE`                                | VATEX code or empty                    | optional BT-121 for category `E`                                                                         |
| `INVOICE_SECTION_19_EXEMPTION_REASON`                              | text                                   | BT-120 for `E` positions in the § 19 regime                                                              |

The category is a **decision aid**, not an automatic function of "gemeinnützig": the nature of the
payment decides. Real membership fees and donations are O; a taxable individual supply is S; E
requires a concrete § 4 UStG basis. The tax advisor sets the category; product types and membership
types carry it, the parameters implement the rest.

The admin UI and the admin API use **percentages** (`tax_rate_percent`, 0–100); `TaxRate.tax_rate`
keeps the fraction (`0.07`). The server validates only that the value is a finite percentage
between 0 and 100, returns a German error message otherwise and performs no tax-law plausibility
check. The category and the rate are separate: the category is `S`, the rate is a percentage.

### Segments

`InvoiceTaxService` resolves the category per position. It splits a payment at interval boundaries
instead of walking days: subscription start and end, a contribution change, a tax-rate change and
each month start delimit a homogeneous segment. The segment weight is still accumulated day by day
as a `Decimal` sum, so segments, weights and the cent shares stay identical to the day-wise
implementation. `InvoiceItem.tax_category`, `tax_exemption_reason` and
`tax_exemption_reason_code` freeze the result; positions without a category derive `Z`/`S` from the
rate.

### O is exclusive

Category O means the document must not contain any other VAT category (EN 16931 BR-O-11/12).
Consequences:

- Coop shares and association membership fees in O always get their own invoice. The membership
  invoice exists whenever the feature is on.
- Product contracts with `O` are built as `product_contracts_out_of_scope`, separate from the
  taxable `product_contracts` document. A member with only O products gets one O document; a member
  with both kinds gets an O document and a taxable one.
- The delivery charge and the solidarity contribution follow the active products and join the
  document that matches their category. A member with a taxable contract and an O solidarity
  contribution without a contract gets the O part on `solidarity_without_product`.
- The builder validates the final item mix; an O/S or O/E mix raises
  `TapirImproperlyConfigured` and creates no document. Validation also checks the § 24 rates, the
  § 19 exemption reason and that the optional position parameters fit the regime.
- An all-O document prints neither the `MwSt.` column nor a net/VAT breakdown: the totals table
  shows only the total amount (`Gesamtkosten` / `Gutschriftsbetrag`). O has no rate (BR-O-05) and
  net equals gross. The ZUGFeRD XML keeps its `ApplicableTradeTax` entry with `VATEX-EU-O`
  (BR-O-10); only the PDF changes.

### Tax identifiers and e-invoice

- S/E/Z documents need a seller VAT identifier or a seller tax registration identifier
  (§ 14 Abs. 4 Nr. 2 UStG; EN 16931 BR-S-02/BR-E-02/BR-Z-02). In the § 19 regime the VAT
  identifier is omitted and the tax number is used instead; the document carries the § 19 note.
- O documents must not contain a VAT identifier (BR-O-02). They use the tax number as BT-32 and,
  because BR-CO-26 needs a seller identifier, also as BT-29. The PDF hides the VAT identifier and
  shows the tax number.
- O has no rate (BR-O-05) and carries `VATEX-EU-O` (BR-O-10). E has rate 0 and needs a reason
  (BR-E-05/BR-E-10). Z has rate 0 and no reason (BR-Z-05/BR-Z-10).
- A § 24 document carries its regime note as `ram:IncludedNote` in the ZUGFeRD XML and in the PDF.
- Negative O positions become document-level allowances in the ZUGFeRD XML, with the O category and
  no rate.

### BestellWizard

`PublicProductTypeSerializer.prices_include_vat` is false when the product type's category is `O`
and true when `TAX_RATE` yields a positive rate. The BestellWizard uses it for the "inkl. MwSt"
text. The solidarity contribution itself is still displayed as a gross amount without a net/gross
split.

### Provisional decisions

Two decisions stay as they are until the tax advisor decides:

- Every document declares **payment means 59** (SEPA direct debit, BT-81), including credit
  notes and credit payouts that are not collected by direct debit.
- A credit note that cannot be mapped to a product contract (admin, joker and delivery charge
  credits) carries the **highest currently active tax rate** of the member
  (`InvoiceTaxService.get_credit_segment`). There is no per-credit tax assignment.

Both are documented, not decided: the payment means code and the tax rate of such a credit note
are open questions for the tax advisor. Code and tests stay unchanged until then.

## Generation and dispatch

Invoices are built **from stored payments**, never from a payment that only exists in memory. That is
why there is no lead time before the billed period: `create_payments_for_this_month` runs at 23:59;
the joker credits are created at 04:00 and the payout repair at 04:45 creates the payout of a credit
that is missing one. The payment export at 05:00 creates any payments that are still missing.
`generate_invoices_for_today` runs at 05:10, after those tasks. The mails go out from the configured
day of the month and time on (`InvoiceMailSchedule`, default: the 1st at 07:00): the beat task runs
every 15 minutes and the task itself checks whether the day and time have been reached. On the first
of a month the same run also processes the previous day, so a credit created after the last regular
run of the previous month still gets its credit note.

```mermaid
sequenceDiagram
    participant Beat as Celery Beat
    participant Pay as create_payments_for_this_month
    participant Joker as create_credits_for_jokers
    participant Repair as repair_missing_credit_payouts
    participant Export as export_payments_for_this_month
    participant Inv as generate_invoices_for_today
    participant Mail as send_invoice_mails_for_today
    Beat->>Pay: 23:59, payments of the month
    Beat->>Joker: 04:00, joker credits and payouts
    Beat->>Repair: 04:45, payouts for credits without one
    Beat->>Export: 05:00, create missing payments, then export
    Beat->>Inv: 05:10, invoices from payments and credits
    Inv->>Inv: skip existing periods (unique member + period + purpose)
    Inv->>Inv: render the PDFs of the new documents
    Beat->>Mail: every 15 min, mails once day and time are reached
    Mail->>Mail: set sent_at, status=sent (a second run is a no-op)
```

Every step is idempotent: a second run creates no second invoice and sends no second mail.

The mail run is configured by three parameters in the "Rechnungen" category:
`INVOICE_MAIL_SEND_ENABLED` (default on), `INVOICE_MAIL_SEND_DAY` (0-based offset from the 1st of the
month, default 0) and `INVOICE_MAIL_SEND_TIME` (`HH:MM`, default `07:00`). `InvoiceMailSchedule`
validates the time and decides whether a run is due. Because the beat task fires every 15 minutes,
a configured minute is reached within a quarter of an hour. From the configured day on, every run
mails everything still unsent, so a missed run or a document created later in the month is caught
up by the next one; the retry window below still bounds how far back a document may be.

The 05:10 cron renders the PDFs of the newly created documents. The download is a lazy fallback:
when a document has no file (tests, demo data, a manual creation, a failed render), the first
access renders it. A second run renders no second document.

`InvoicePdfRenderer.render_invoice` stores the bytes in `ExportedFile.file` (a `BinaryField`) and
links the rows through `Invoice.pdf_file`/`Invoice.zugferd_file`; that is the only place where the
documents are written to the database. The cron does it for new documents; a download does it
lazily when a file is missing.

An invoice is dated the **start of the period it bills** (`InvoiceBuilder.get_invoice_date`): the
period start even when the run happens later in the same period, and today while the period has not
started yet. A backfill (`invoices create --reference-date …`) and the demo data build past periods
and therefore produce past invoices with past dates. The payment term
(`INVOICE_PAYMENT_TERM_DAYS`) is added to that date, so for past periods the due date is
past too, and the number takes its year, month and day from that invoice date.

The seven-day mail retry window stays. A regular invoice is measured by its invoice date; a regular
credit note by its period end, because it carries the start of the corrected period as its invoice
date and can be generated later in that month. A cancellation credit note is dated the day of the
cancellation (its period is the period of the cancelled invoice, which may lie months back), so its
window follows that date. A late credit note is still mailed; a backfill is not; a
cancelled document is never mailed.

## Numbering

`InvoiceNumberService` gives every document its number. The pattern is a parameter, the counter
lives in `InvoiceNumberSequence`:

| Parameter                                     | Meaning                                                                |
| --------------------------------------------- | ---------------------------------------------------------------------- |
| `wirgarten.invoice.number.prefix`             | Pattern for invoices, default `RE-{YEAR}-{MONTH}-{INVOICE_NUMBER}`     |
| `wirgarten.invoice.credit_note.number.prefix` | Pattern for credit notes, default `GU-{YEAR}-{MONTH}-{INVOICE_NUMBER}` |
| `wirgarten.invoice.number.zero_pad_length`    | Digits of `{INVOICE_NUMBER}`, default 4                                |
| `wirgarten.invoice.number.start_value`        | First counter value of a new sequence, default 1                       |
| `wirgarten.invoice.number.reset_yearly`       | Restart at the start value each year, default on                       |

Tokens: `{YEAR}` (four digits), `{MONTH}` (two), `{DAY}` (two) and `{INVOICE_NUMBER}`, which is
mandatory - a pattern without it would repeat numbers. `{MONTH}` is only rendered: the counter keeps
running over the year, so the numbers stay unique even though they look monthly. The pattern and the
padding are read for each assigned number, so changing them affects the next number; numbers already
stored on a document keep their value. With `reset_yearly` on, the pattern must contain `{YEAR}`,
otherwise the first invoice of the new year collides with the previous year (the unique constraint
on `Invoice.number` rejects it).

## Membership fees for members with products

The parameter `wirgarten.associations.membership_fee_waived_with_products` ("Vereinsbeiträge mit
Produkten verrechnen") waives the association membership fee for a member who has at least one
product contract. The waiver applies per billed payment rhythm period and is all-or-nothing: any
overlap between a product contract and the rhythm period waives the membership fee for the whole
period, not only for the overlapping days. It is a rule of the payment generation
(`MonthPaymentBuilderAssociationMembership`), not of the invoice builder: when the member has a
subscription that overlaps the billed payment rhythm period, no membership `Payment` is created for
that period. Because invoices are built from the stored payments, no membership invoice and no
membership position on the product invoice follow from it: the membership invoice is simply not
created for such a member.

Example: a member with a monthly payment rhythm and a membership from 1 January has a product
contract that starts on 20 January. The contract covers 12 of the 31 days of the January rhythm
period, yet the whole January membership fee is waived. With a yearly rhythm, the same overlap
would waive the entire yearly rhythm period.

Trial subscriptions count as product contracts: a member in the trial period has products and pays
no membership fee for that rhythm period. The rule is evaluated when a payment is generated;
payments that already exist stay, and so do the invoices built from them. To bring an existing data
set in line after enabling the parameter, rebuild the payments
(`manage.py rebuild_payment_history`) or regenerate the demo data (`populate --reset_all`;
the organization profile used for the demo enables the parameter).

The BestellWizard still displays the membership price: the waiver is a billing rule, not a price
shown to the member.

## Access

Three paths, one authorisation each:

```mermaid
flowchart LR
    A[Member area\n/invoices/] -->|logged in user| B[own invoices only]
    C[Admin view\n/invoices/admin/] -->|payments.view| D[invoices and credit notes, status, filters, actions]
    E[Mail link\n/invoices/t/&lt;token&gt;] -->|signed token, 30 days| F[one invoice, no login]
```

The member area `/invoices/` is a React island: it loads the invoice list endpoint and has no
server rendered fallback, so it needs JavaScript like the other React islands. The invoice card on
the member detail page is server rendered and stays available without JavaScript.

The admin list is a React island as well. The page (`InvoiceAdminListView`) is only a shell that
renders the finance tabs and mounts `src_frontend/invoice_admin_list`; the rows, the filters, the
selection, the sums and the action modal come from `InvoiceAdminListApiView` (one page of rows plus
the sums over the whole filtered list) and `InvoiceAdminListConfigApiView` (filter options). The
row builder (`tapir/invoice/services/invoice_admin_list_row_builder.py`) decides what a row offers:
it sets `deletable`, `cancellable`, `reissuable` and `mailable`, so the page never has to repeat
the cancellation rules. The table, the filter card and the action modal follow the pattern of the
member and payments lists: `TapirHelpButton` for every "?", `FilterCard`, `SortableTableHeader`,
`BootstrapPagination` and the filters in the URL query, so a filtered list can be linked.

The admin actions (send, re-render, delete, cancel and reissue) need `payments.manage`. An expired or
manipulated token does not deliver a PDF but a page that points to the member area.
`invoice_preview` renders inline (so a click opens the PDF), `invoice_download` as an attachment;
both allow the invoice's own member and the invoice admins.

The admin list is called "Rechnungen & Gutschriften". It is a tab group: the tab **Rechnungen**
shows the regular invoices (RE) and the tab **Gutschriften** the credit notes (GU), each with their
own page and only their own document type. Every page shows the document status and send date next
to the invoice date (Erstellt/Versendet/Storniert) as colored status badges. A "?" next to the
heading, the status column, the status filter and the "Verträge" column opens the explanation as a
click popover (`TapirHelpButton`), because the texts are too long for a hover tooltip. Every "?" is
the small `help_outline` variant and sits inline with its label, so a heading, a column header or a
filter label keeps its "?" on the same line. The status filter offers created, sent and cancelled;
draft is an internal intermediate state and not offered. "Stornieren" opens one modal with
**Löschen**, **Stornieren** and **Stornieren und neu erzeugen**; it replaces the former separate
delete button. The endpoint answers 409 with `invoice_sent`, `invoice_has_credit_note`,
`invoice_cancellation_credit_note`, `invoice_cancelled` or `invoice_is_credit_note`.

The number of a document links to its inline preview and the member name to the member detail page;
a coop-share row shows "–" in the period column, because a capital contribution has no service
period. Each item description links to the payment list filtered by that member, growing period,
month and payment type, so an administrator can see which payments the snapshot was built from.

The member level list `/payments/payment_list` is the tab **Zahlungen** under the group tab
"Zahlungen & Auszahlungen"; the tab **Auszahlungen** (`/payments/payment_list_payouts`) shows only
the credit payouts. The payment page shows each payment with its invoice number (Rechnungsnr.), the
credit-note number (Gutschriftsnr.), the member, due date, export month, period, payment type,
purpose and the "Zahlungsbetrag" amount column. The payouts page shows the credit payouts: each
payout is its own row, enriched with the credit's purpose and comment, the "Auszahlungsbetrag"
amount column and the credit actions (create, edit, delete, mark paid) which operate on the
`MemberCredit` behind it. Both lists filter by search, member, growing period, month, year, status
and payment type, and sort by due date, export month, period, status, name, mandate reference,
invoice and credit-note number and the amount column; the e-mail and IBAN columns and their sort
options have been removed. The type filter follows the tab: "Zahlungen" omits the payout type,
"Auszahlungen" offers only it, so the dropdown never offers a type whose rows cannot occur on the
current tab. The year filter is a dropdown that offers exactly the years that occur,
newest first. The `/payments/credit_list` redirects to the payouts page permanently. "Als bezahlt
markieren" sets the payout status to `PAID` and its `paid_on`; the payment control will eventually
derive that from the bank statement. Editing or deleting a credit needs its payout in status
`OPEN`, outside an export transaction and without a credit note; marking paid only requires a
payout that is not `PAID` yet.

The member detail page shows a "Rechnungen" card below the "Nächste Zahlung" card while the feature
is on; the payments card stays visible next to it (the invoice card lists documents, the payments
card the payment series). The card shows the current invoice and the next two, even when they fall
into the next growing period. "Alle Rechnungen" opens a modal with all upcoming invoices of the
current and the next growing period; "Vergangene Rechnungen anzeigen" adds the past periods. A
"?" next to the card and modal heading explains the preview rows. The rows are built with
`MemberInvoiceOverviewService.build_rows`, so a missing current or next invoice appears as a
"VORSCHAU" row - those preview rows are not stored invoices, the service builds them from the
payments `MonthPaymentBuilder` estimates for the coming months (the same in-memory mechanism the
future payments card uses). `member_invoice_card.css` turns the table into a block per invoice on a
narrow card (container query) and keeps the table in the wide modal.

The cron renders the documents; every download path delivers the **ZUGFeRD** document:
`build_pdf_response` (member area, mail token, inline preview) prefers `zugferd_file` and renders
it on first access when it is missing (`with_zugferd=True`); only when the mandatory settings for
the e-invoice are missing (no VAT id, no SEPA mandate reference, …) no ZUGFeRD file can be built and
the plain PDF is delivered. The month ZIP also prefers `zugferd_file` but does not render: it
contains only documents that already have a file.

`/invoices/admin/reconciliation/` (`payments.view`, sidebar entry "Zahlungskontrolle") is the
reconciliation table: one row per member with the invoiced amount (invoices plus credit notes) next
to the debited amount (direct debits minus credit payouts), the difference and a mismatch flag,
filterable by growing period and reducible to the rows with a difference. The page and its sidebar
entry are optional: the parameter "Zahlungskontrolle aktivieren"
(`INVOICE_RECONCILIATION_ENABLED`) is off by default and on in the integration tests.
`InvoiceReconciliationService` documents the rule and its intentional exceptions; the table is a
diagnosis aid for the test data and the builders, not a legal report.

## Cancelling and reissuing invoices

Only regular invoices are cancellable; credit notes are tax documents and stay untouched. A
cancelled document cannot be cancelled again. A document whose status is `sent` or whose `sent_at`
is set cannot be deleted; a document with a credit note or a cancellation credit note cannot be
deleted either. A cancelled document that was never sent and has no credit note may be deleted.

A sent document is cancelled instead: the status becomes `cancelled`, `sent_at` stays as it was, the
document stays visible in the admin list, the member card, the API and every download, and it is
never mailed. Cancelling optionally creates a cancellation credit note that reverses every position
of the original invoice (`unit_price_net`, `amount_net` and `amount_gross` negated; quantity, kind,
tax rate, `tax_category` and the exemption reason and code copied unchanged), references the
original invoice, gets its own number and is dated the day of the cancellation. The credit note is
**mailed automatically**: `InvoiceCancellationService.cancel` sends it right away through
`InvoiceMailSender.send_invoice_mail`, so the member receives the correction immediately. The
nightly run (`send_unsent_invoices_until`) deliberately skips cancellation credit notes, so this
admin action is the only channel that mails them.

Cancelling settles the payment side: unexported payments are deleted or reduced by the cancelled
share; exported/paid payments stay and get a `MemberCredit` (source "Storno") with a negative
"Auszahlung". The refund credit is linked through `InvoiceItem.member_credit` to the cancellation
credit note, and `InvoiceBuilder._build_items_for_credits` skips credits that already have invoice
items, so no second credit note is created. A refund requires the credit note; without it the
endpoint answers 409 `invoice_refund_requires_credit_note`. Reissue never calls the settlement, so
the replacement keeps the same payment flow. Payments shared with another active invoice abort with
`invoice_payment_shared`; delete refuses exported payments with `invoice_payment_exported`.

**Stornieren und neu erzeugen** rebuilds only the selected document from its payment links with the
current tax configuration. The old document is deleted when it was never sent; otherwise it stays
cancelled (optionally with a credit note). The replacement derives its purpose from the current
configuration, gets a new number, today's invoice date and the old due date. It aborts with 409
`invoice_has_no_payments`, `invoice_has_no_rebuildable_items`, `invoice_purpose_conflict` or
`invoice_reissue_ambiguous` instead of silently dropping positions. Other documents of the member
remain unchanged.

The partial unique constraint `unique_invoice_member_period_start_purpose` covers only active
regular invoices, so a cancelled document and its replacement can coexist. Normal invoice generation
still treats a cancelled invoice as existing and does not recreate it; only the explicit reissue
action ignores the old document.

The batch command mirrors the paths:

```bash
make manage ARGS="invoices delete --reference-date 2026-01-01 --dry-run"
make manage ARGS="invoices cancel --reference-date 2026-01-01 --create-credit-note"
```

`invoices delete` refuses sent documents, documents with a credit note and cancellation credit
notes; `invoices cancel` skips already cancelled or credited invoices. The hard delete of
`InvoiceDeletionService` is reserved for the data reset, which removes the credit notes first.

Cancelled invoices and cancellation credit notes are void for the payment control:
`InvoiceReconciliationService` excludes both from the invoiced amount, so the remaining debit and
payout explain the money flow. A cancelled invoice without a correction and with a debit shows as a
mismatch.

The settlement plan is computed before any mutation and locks the payment rows. Unexported payments
are deleted when the payment equals the cancelled share, otherwise reduced; exported/paid payments
are refunded for the invoice's gross share. The member credit source is "Storno", its purpose names
the invoice and its payout is the negative "Auszahlung".

## Credits and payouts

A member credit is a tax correction and a refund at the same time. The credit note (GU) is an
invoice with `document_type=credit_note`, negative positions and the reference to the corrected
invoice; it stays the tax document. The refund is a **negative `Payment` of type "Auszahlung"**
dated to the credit's month, and `MemberCredit.payout_payment` links the two. The payout is not a
tax document: its intended use is configurable and names the payout, not the corrected invoice.

Every credit creates its payout once: joker credits when they can no longer be cancelled,
overpayment and pickup-location credits when they are created, admin credits immediately, and
cancellation refunds when the invoice is cancelled. A cancellation refund credit uses
`source="Storno"` and the cancellation credit note as its document; it is created by
`InvoicePaymentSettlementService.create_refund_credit`. A credit
that was already settled keeps `payout_payment=NULL` and is not
paid out a second time. A credit that is neither paid out nor settled (an interrupted run, an
import) is repaired by `repair_credit_payouts` and by the nightly
`repair_missing_credit_payouts` task at 04:45; both use `CreditPayoutRepairService` and are
idempotent. In the reconciliation table the payouts are their own column, so a payout
never looks like a missing direct debit.

The SEPA payment export writes ISO 20022 XML: direct debits as `pain.008.001.08` and credit
transfers, including the credit payouts, as `pain.001.001.09`. A payout therefore leaves with the
regular payment export, not as a separate file.

## Payment status

A payment carries a `status`. The values are `OPEN` ("Offen"), `EXPORTED` ("An Bank gemeldet") and
`PAID` ("Bezahlt"). The export marks every payment it puts into a transaction as `EXPORTED`. `PAID`
is reserved for money that has actually been paid: "Als bezahlt markieren" in the payment list sets
it together with `paid_on`, the day the money was received or paid out; the payment control will
eventually derive it from the bank statement. The statuses are `OPEN`, `EXPORTED` and `PAID`;
`DUE` is not used. An exported direct debit is not displayed as paid. The future payments of the
member page are selected by due date and
`OPEN` status, for the same reason.

## E-invoice

The rendered file is a PDF/A-3b with an embedded `factur-x.xml` (UN/CEFACT CrossIndustryInvoice,
profile EN 16931) and an XMP packet that declares both the PDF/A identification and the Factur-X
document. Four details cost an iteration with the validator and are easy to get wrong: the CII child
order (line items before the header agreement, address before the tax registration), empty elements
(PEPPOL-EN16931-R008 forbids them), **negative positions** (BR-27 forbids a negative Item net price
(BT-146), and a reduced solidarity contribution produces exactly such a payment - the solidarity
builder is the one builder with `allow_negative_amounts`; such a position becomes a document level
allowance (BG-20) with the positive amount, so the line items carry the positive positions, the line
total is their sum, the allowance total goes into BT-107 and `BT-109 = BT-106 - BT-107` stays the
same amount), and the **date time namespace**: the preceding invoice date (BT-25) is a
`qdt:FormattedDateTimeType` and needs `qdt:DateTimeString`, while the issue date, the delivery date
and the billing period use `udt:DateTimeString`. A credit note is unaffected by the negative-position
rule: its values are positive after the sign flip, so it stays a pure line document with type 381 -
but it is the only document that writes BT-25 and therefore the only one that hits the date time
namespace.

`InvoiceSettingsValidator` collects everything an EN 16931 invoice needs; while something is missing
the renderer produces **no** ZUGFeRD file (the plain PDF still works) and logs the missing fields.
Covered and tested per field: VAT id, creditor identifier, site name/street/postcode/city, contact
e-mail, contact person, and per member address, e-mail and SEPA mandate reference.

The conformance test runs the real validator:

```bash
docker compose build mustang && docker compose up -d mustang
INVOICE_VALIDATION=1 make test-app APP=invoice
```

It renders an invoice and asks Mustang (which embeds veraPDF) to validate it, an invoice with a
negative position, a credit note (381 plus BT-25) and the negative case: a plain PDF without embedded
XML must be rejected. Without `INVOICE_VALIDATION` the test skips itself; with the flag set and an
unreachable container it fails.

## Working with invoices

```bash
make manage ARGS="invoices list --reference-date 2026-01-15"
make manage ARGS="invoices create --reference-date 2026-01-01"     # backfill
make manage ARGS="invoices delete --reference-date 2026-01-01 --dry-run"
make manage ARGS="invoices cancel --reference-date 2026-01-01 --create-credit-note"
make manage ARGS="repair_credit_payouts --dry-run"
```

Sending is not part of the batch command: the admin action "Per E-Mail senden", the send endpoint
and the scheduled mail run all use `InvoiceMailSender`.

`populate --reset_all` generates demo invoices for **every growing period** the generator created, the
past ones included; it clears invoices and the number sequence before the members, so the `PROTECT`
on `Invoice.member` cannot block a reset. Demo invoices have no PDF yet - open one and use
"Neu erstellen" to render it.

The `invoices create` command and the demo data generator do not render; the cron renders the
documents of new invoices. A missing file is rendered on first access or with "Neu erstellen".

`populate` also releases a default mail for every **required** transactional trigger
(`EmailConfigurationGenerator`, same as the bidding round stack): without a released
`EmailConfigurationVersion` a trigger is registered in code but has nothing to render, so the
invoice mail (`invoice_created`) would never leave the instance. With it, the admin send action and
the scheduled mail run really send the mail.

`populate --reset_all` can generate a larger organization profile: 226 members, three harvest share
sizes, eleven regular pickup locations (six of them with a per-delivery surcharge) plus a generated
home delivery location, and two membership types. Every share member gets **one subscription per
growing period** - the previous, current and next season - and each season is filled up to just
below the harvest share capacity (223 of 230 share units). Together with the backdated invoice dates
that is what makes the demo show invoices for every season and not only for the current one.

The demo data sets the tax category per product type: the Vierlande profile bills as out of scope
(`O`), the other profiles from `TaxRate`; every membership type, coop shares and the solidarity
contribution without a contract are `O` in every profile.

The suite enables `INVOICE_MODULE_ENABLED` and `INVOICE_ENABLED` in `TapirIntegrationTest.setUp`, so
the feature is exercised by default; a test that needs it off sets the parameter itself. The env
setting is the temporary outer kill switch and can hide the whole feature before it is ready.

## Test data profiles

`make populate --reset_all --org <name>` generates one profile per real organisation. The profile
registry lives in `tapir/utils/services/test_data_generation/survey_profile.py`:

| Profile            | Legal form  | Products          | Delivery charge       | Membership | Solidarity (without contract) | Regime     |
| ------------------ | ----------- | ----------------- | --------------------- | ---------- | ----------------------------- | ---------- |
| `SCHINKELER_HOEFE` | association | 7 %, Hühner 7.8 % | off, follows products | O          | S 7 %                         | STANDARD   |
| `BIOTOP`           | coop        | 7 %               | off, follows products | —          | E                             | STANDARD   |
| `SUPERSCHMELZ`     | coop        | 7 %               | S 19 %, on            | —          | S 7 %                         | STANDARD   |
| `KATRINGER`        | coop        | 7.8 %             | off, follows products | —          | S 7.8 %                       | SECTION_24 |
| `HALL`             | coop        | 7.8 %             | off, follows products | —          | S 7.8 %                       | SECTION_24 |
| `LANDLMUEHLE`      | coop        | 7 %               | off, follows products | —          | S 7 %                         | STANDARD   |
| `FALKENHOF`        | company     | 7.8 %             | off, follows products | —          | S 7.8 %                       | SECTION_24 |
| `LEISTENMUEHLE`    | company     | 7 %               | off, follows products | —          | S 7 %                         | STANDARD   |
| `TANNBERG`         | company     | 10 %              | off, follows products | —          | S 10 %                        | SECTION_24 |
| `ODERSCHWALBE`     | association | 7 %               | S 19 %, off           | O          | O                             | STANDARD   |
| `WIRGARTEN`        | coop        | 7 %               | off, follows products | —          | S 7 %                         | STANDARD   |

`VEREIN` and `VIERLANDE` keep their existing profiles; `VIERLANDE` explicitly bills products,
delivery charge, membership and solidarity as `O`. The generic example columns and the apple-juice
sale are not part of the test data. `TANNBERG` (10 %, Austria) and `SCHINKELER_HOEFE` (7 % + 7.8 %
under one global regime) are approximations, not legal advice.

## Open points

| Topic                                                          | State                                                                                                                                                                                            |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Lead time before the period                                    | decided: none, see above                                                                                                                                                                         |
| "Minimal PDF" switch, black/white, size options                | wired: `kind=minimal` writes one PDF without the e-invoice part with `optimize_images`/`jpeg_quality=60`; a black/white mode is pointless for a text-only template                               |
| Invoices that are still to come (previews)                     | shown on the member page from the estimated payments, marked "VORSCHAU"; normal invoices only for periods that have not ended yet, credit notes also for past periods                            |
| VAT treatment                                                  | implemented per position: product types carry `TAX_RATE`/`O`, memberships and coop shares are `O`, the regime parameter selects § 12, § 24 or § 19. The tax advisor confirms the classification. |
| Product type with `TaxRate` 0                                  | treated as `Z` (zero rated); an exempt (`E`) product type would need a separate rule.                                                                                                            |
| Payment means and credit tax rate                              | provisional: every document declares payment means 59, a credit note without a product contract takes the highest active rate; the tax advisor has not decided yet                               |
| `PAID` from a bank statement                                   | not implemented: the mark-paid action sets `PAID` and `paid_on`, a statement import does not exist yet                                                                                           |
| Mandate reference, creditor identifier and contact in the mail | provided; electronic addresses and the buyer reference are configurable                                                                                                                          |
| XRechnung                                                      | not targeted: the documents declare EN 16931, so the XRechnung-only notices stay notices                                                                                                         |
| CSV export column set                                          | still to be agreed with the tax advisor                                                                                                                                                          |
| Dunning (Mahnwesen)                                            | not implemented; the status is reserved                                                                                                                                                          |
