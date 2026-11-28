# payments

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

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
    LogEntry <|-- MemberCreditCreatedLogEntry
    LogEntry <|-- MemberCreditSettledLogEntry
    MemberPaymentRhythm "*" --> "1" Member : member CASCADE
    LogEntry <|-- MemberPaymentRhythmChangeLogEntry
    PaymentExportExclusionPeriod "*" --> "1" Member : member CASCADE
    LogEntry <|-- PaymentExportExclusionPeriodCreatedLogEntry
    LogEntry <|-- PaymentExportExclusionPeriodDeletedLogEntry
    LogEntry <|-- PaymentExportExclusionPeriodUpdatedLogEntry
```
