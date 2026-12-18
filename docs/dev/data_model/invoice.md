# invoice

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [Invoice](#invoice), [InvoiceCancelledLogEntry](#invoicecancelledlogentry), [InvoiceCreatedLogEntry](#invoicecreatedlogentry), [InvoiceDeletedLogEntry](#invoicedeletedlogentry), [InvoiceItem](#invoiceitem), [InvoiceNumberSequence](#invoicenumbersequence)

## References between apps

References to:

- [log](log.md): inherits 3
- [payments](payments.md): SET_NULL 1
- [wirgarten](wirgarten.md): PROTECT 1, SET_NULL 4

Not referenced by other apps.

## Entity relationship diagram

```mermaid
erDiagram
    Invoice {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        ForeignKey growing_period FK
        CharField purpose
        CharField document_type
        DateField period_start
        DateField period_end
        DateField invoice_date
        DateField due_date
        CharField number UK
        CharField status
        ForeignKey pdf_file FK
        ForeignKey zugferd_file FK
        CharField tax_regime
        CharField tax_note
        DateTimeField sent_at
        ForeignKey references_invoice FK
    }
    InvoiceCancelledLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
    }
    InvoiceCreatedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
    }
    InvoiceDeletedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
    }
    InvoiceItem {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey invoice FK
        ForeignKey payment FK
        ForeignKey member_credit FK
        CharField product_name
        CharField period_text
        CharField kind
        DecimalField quantity
        DecimalField unit_price_net
        DecimalField tax_rate
        CharField tax_category
        CharField tax_exemption_reason
        CharField tax_exemption_reason_code
        DecimalField amount_net
        DecimalField amount_gross
    }
    InvoiceNumberSequence {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField document_type
        PositiveSmallIntegerField year
        PositiveIntegerField next_value
    }
    Member ||--o{ Invoice : "member PROTECT"
    GrowingPeriod |o--o{ Invoice : "growing_period SET_NULL"
    ExportedFile |o--o{ Invoice : "pdf_file SET_NULL"
    ExportedFile |o--o{ Invoice : "zugferd_file SET_NULL"
    Invoice |o--o{ Invoice : "references_invoice SET_NULL"
    LogEntry ||--o| InvoiceCancelledLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| InvoiceCreatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| InvoiceDeletedLogEntry : "logentry_ptr CASCADE"
    Invoice ||--o{ InvoiceItem : "invoice CASCADE"
    Payment |o--o{ InvoiceItem : "payment SET_NULL"
    MemberCredit |o--o{ InvoiceItem : "member_credit SET_NULL"
```

## Class diagram

```mermaid
classDiagram
    class Invoice {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +ForeignKey growing_period
        +CharField purpose
        +CharField document_type
        +DateField period_start
        +DateField period_end
        +DateField invoice_date
        +DateField due_date
        +CharField number
        +CharField status
        +ForeignKey pdf_file
        +ForeignKey zugferd_file
        +CharField tax_regime
        +CharField tax_note
        +DateTimeField sent_at
        +ForeignKey references_invoice
    }
    class InvoiceCancelledLogEntry {
        +HStoreField values
    }
    class InvoiceCreatedLogEntry {
        +HStoreField values
    }
    class InvoiceDeletedLogEntry {
        +HStoreField values
    }
    class InvoiceItem {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey invoice
        +ForeignKey payment
        +ForeignKey member_credit
        +CharField product_name
        +CharField period_text
        +CharField kind
        +DecimalField quantity
        +DecimalField unit_price_net
        +DecimalField tax_rate
        +CharField tax_category
        +CharField tax_exemption_reason
        +CharField tax_exemption_reason_code
        +DecimalField amount_net
        +DecimalField amount_gross
    }
    class InvoiceNumberSequence {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField document_type
        +PositiveSmallIntegerField year
        +PositiveIntegerField next_value
    }
    Invoice "*" --> "1" Member : member PROTECT
    Invoice "*" --> "0..1" GrowingPeriod : growing_period SET_NULL
    Invoice "*" --> "0..1" ExportedFile : pdf_file SET_NULL
    Invoice "*" --> "0..1" ExportedFile : zugferd_file SET_NULL
    Invoice "*" --> "0..1" Invoice : references_invoice SET_NULL
    LogEntry <|-- InvoiceCancelledLogEntry
    LogEntry <|-- InvoiceCreatedLogEntry
    LogEntry <|-- InvoiceDeletedLogEntry
    InvoiceItem "*" --> "1" Invoice : invoice CASCADE
    InvoiceItem "*" --> "0..1" Payment : payment SET_NULL
    InvoiceItem "*" --> "0..1" MemberCredit : member_credit SET_NULL
    click ExportedFile href "../wirgarten/#exportedfile"
    click GrowingPeriod href "../wirgarten/#growingperiod"
    click Invoice href "#invoice"
    click InvoiceCancelledLogEntry href "#invoicecancelledlogentry"
    click InvoiceCreatedLogEntry href "#invoicecreatedlogentry"
    click InvoiceDeletedLogEntry href "#invoicedeletedlogentry"
    click InvoiceItem href "#invoiceitem"
    click InvoiceNumberSequence href "#invoicenumbersequence"
    click LogEntry href "../log/#logentry"
    click Member href "../wirgarten/#member"
    click MemberCredit href "../payments/#membercredit"
    click Payment href "../wirgarten/#payment"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### Invoice

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | PROTECT |
| growing_period | [wirgarten.GrowingPeriod](wirgarten.md#growingperiod) | SET_NULL |
| pdf_file | [wirgarten.ExportedFile](wirgarten.md#exportedfile) | SET_NULL |
| zugferd_file | [wirgarten.ExportedFile](wirgarten.md#exportedfile) | SET_NULL |
| references_invoice | [Invoice](#invoice) | SET_NULL |

| Referenced by | Field | Kind |
|---|---|---|
| [Invoice](#invoice) | references_invoice | SET_NULL |
| [InvoiceItem](#invoiceitem) | invoice | CASCADE |

### InvoiceCancelledLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### InvoiceCreatedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### InvoiceDeletedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### InvoiceItem

| Field | References | Kind |
|---|---|---|
| invoice | [Invoice](#invoice) | CASCADE |
| payment | [wirgarten.Payment](wirgarten.md#payment) | SET_NULL |
| member_credit | [payments.MemberCredit](payments.md#membercredit) | SET_NULL |

Not referenced by other models.

### InvoiceNumberSequence

References no other model.

Not referenced by other models.
