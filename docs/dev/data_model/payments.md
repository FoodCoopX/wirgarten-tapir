# payments

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [MemberCredit](#membercredit), [MemberCreditCreatedLogEntry](#membercreditcreatedlogentry), [MemberCreditSettledLogEntry](#membercreditsettledlogentry), [MemberPaymentRhythm](#memberpaymentrhythm), [MemberPaymentRhythmChangeLogEntry](#memberpaymentrhythmchangelogentry), [PaymentExportExclusionPeriod](#paymentexportexclusionperiod), [PaymentExportExclusionPeriodCreatedLogEntry](#paymentexportexclusionperiodcreatedlogentry), [PaymentExportExclusionPeriodDeletedLogEntry](#paymentexportexclusionperioddeletedlogentry), [PaymentExportExclusionPeriodUpdatedLogEntry](#paymentexportexclusionperiodupdatedlogentry)

## References between apps

References to:

- [deliveries](deliveries.md): PROTECT 1
- [log](log.md): inherits 6
- [wirgarten](wirgarten.md): CASCADE 3, PROTECT 1, SET_NULL 1

Referenced by:

- [invoice](invoice.md): SET_NULL 1

## Entity relationship diagram

```mermaid
erDiagram
    MemberCredit {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        DateField due_date
        ForeignKey member FK
        DecimalField amount
        CharField purpose
        TextField comment
        DateTimeField settled_on
        CharField source
        ForeignKey pickup_location FK
        OneToOneField joker FK
        OneToOneField payout_payment FK
    }
    MemberCreditCreatedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
    }
    MemberCreditSettledLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
    }
    MemberPaymentRhythm {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        CharField rhythm
        DateField valid_from
    }
    MemberPaymentRhythmChangeLogEntry {
        OneToOneField logentry_ptr PK
        CharField old_rhythm
        CharField new_rhythm
        DateField valid_from
    }
    PaymentExportExclusionPeriod {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        DateField start_date
        DateField end_date
        TextField comment
    }
    PaymentExportExclusionPeriodCreatedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
    }
    PaymentExportExclusionPeriodDeletedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
    }
    PaymentExportExclusionPeriodUpdatedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField old_values
        HStoreField new_values
    }
    Member ||--o{ MemberCredit : "member CASCADE"
    PickupLocation |o--o{ MemberCredit : "pickup_location PROTECT"
    Joker |o--o| MemberCredit : "joker PROTECT"
    Payment |o--o| MemberCredit : "payout_payment SET_NULL"
    LogEntry ||--o| MemberCreditCreatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberCreditSettledLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ MemberPaymentRhythm : "member CASCADE"
    LogEntry ||--o| MemberPaymentRhythmChangeLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ PaymentExportExclusionPeriod : "member CASCADE"
    LogEntry ||--o| PaymentExportExclusionPeriodCreatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| PaymentExportExclusionPeriodDeletedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| PaymentExportExclusionPeriodUpdatedLogEntry : "logentry_ptr CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class MemberCredit {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +DateField due_date
        +ForeignKey member
        +DecimalField amount
        +CharField purpose
        +TextField comment
        +DateTimeField settled_on
        +CharField source
        +ForeignKey pickup_location
        +OneToOneField joker
        +OneToOneField payout_payment
    }
    class MemberCreditCreatedLogEntry {
        +HStoreField values
    }
    class MemberCreditSettledLogEntry {
        +HStoreField values
    }
    class MemberPaymentRhythm {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +CharField rhythm
        +DateField valid_from
    }
    class MemberPaymentRhythmChangeLogEntry {
        +CharField old_rhythm
        +CharField new_rhythm
        +DateField valid_from
    }
    class PaymentExportExclusionPeriod {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +DateField start_date
        +DateField end_date
        +TextField comment
    }
    class PaymentExportExclusionPeriodCreatedLogEntry {
        +HStoreField values
    }
    class PaymentExportExclusionPeriodDeletedLogEntry {
        +HStoreField values
    }
    class PaymentExportExclusionPeriodUpdatedLogEntry {
        +HStoreField old_values
        +HStoreField new_values
    }
    MemberCredit "*" --> "1" Member : member CASCADE
    MemberCredit "*" --> "0..1" PickupLocation : pickup_location PROTECT
    MemberCredit "0..1" --> "0..1" Joker : joker PROTECT
    MemberCredit "0..1" --> "0..1" Payment : payout_payment SET_NULL
    LogEntry <|-- MemberCreditCreatedLogEntry
    LogEntry <|-- MemberCreditSettledLogEntry
    MemberPaymentRhythm "*" --> "1" Member : member CASCADE
    LogEntry <|-- MemberPaymentRhythmChangeLogEntry
    PaymentExportExclusionPeriod "*" --> "1" Member : member CASCADE
    LogEntry <|-- PaymentExportExclusionPeriodCreatedLogEntry
    LogEntry <|-- PaymentExportExclusionPeriodDeletedLogEntry
    LogEntry <|-- PaymentExportExclusionPeriodUpdatedLogEntry
    click Joker href "../deliveries/#joker"
    click LogEntry href "../log/#logentry"
    click Member href "../wirgarten/#member"
    click MemberCredit href "#membercredit"
    click MemberCreditCreatedLogEntry href "#membercreditcreatedlogentry"
    click MemberCreditSettledLogEntry href "#membercreditsettledlogentry"
    click MemberPaymentRhythm href "#memberpaymentrhythm"
    click MemberPaymentRhythmChangeLogEntry href "#memberpaymentrhythmchangelogentry"
    click Payment href "../wirgarten/#payment"
    click PaymentExportExclusionPeriod href "#paymentexportexclusionperiod"
    click PaymentExportExclusionPeriodCreatedLogEntry href "#paymentexportexclusionperiodcreatedlogentry"
    click PaymentExportExclusionPeriodDeletedLogEntry href "#paymentexportexclusionperioddeletedlogentry"
    click PaymentExportExclusionPeriodUpdatedLogEntry href "#paymentexportexclusionperiodupdatedlogentry"
    click PickupLocation href "../wirgarten/#pickuplocation"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### MemberCredit

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |
| pickup_location | [wirgarten.PickupLocation](wirgarten.md#pickuplocation) | PROTECT |
| joker | [deliveries.Joker](deliveries.md#joker) | PROTECT |
| payout_payment | [wirgarten.Payment](wirgarten.md#payment) | SET_NULL |

| Referenced by | Field | Kind |
|---|---|---|
| [invoice.InvoiceItem](invoice.md#invoiceitem) | member_credit | SET_NULL |

### MemberCreditCreatedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### MemberCreditSettledLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### MemberPaymentRhythm

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |

Not referenced by other models.

### MemberPaymentRhythmChangeLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### PaymentExportExclusionPeriod

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |

Not referenced by other models.

### PaymentExportExclusionPeriodCreatedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### PaymentExportExclusionPeriodDeletedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### PaymentExportExclusionPeriodUpdatedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.
