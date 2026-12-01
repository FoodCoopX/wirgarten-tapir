# utils

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

## Entity relationship diagram

```mermaid
erDiagram
    CoopSharesImportUpdatedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField old_values
        HStoreField new_values
    }
    CoopSharesImportedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
    }
    MemberImportUpdatedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField old_values
        HStoreField new_values
    }
    MemberImportedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
    }
    SubscriptionImportUpdatedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField old_values
        HStoreField new_values
    }
    SubscriptionImportedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
    }
    LogEntry ||--o| CoopSharesImportUpdatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| CoopSharesImportedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberImportUpdatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberImportedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| SubscriptionImportUpdatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| SubscriptionImportedLogEntry : "logentry_ptr CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class CoopSharesImportUpdatedLogEntry {
        +HStoreField old_values
        +HStoreField new_values
    }
    class CoopSharesImportedLogEntry {
        +HStoreField values
    }
    class MemberImportUpdatedLogEntry {
        +HStoreField old_values
        +HStoreField new_values
    }
    class MemberImportedLogEntry {
        +HStoreField values
    }
    class SubscriptionImportUpdatedLogEntry {
        +HStoreField old_values
        +HStoreField new_values
    }
    class SubscriptionImportedLogEntry {
        +HStoreField values
    }
    LogEntry <|-- CoopSharesImportUpdatedLogEntry
    LogEntry <|-- CoopSharesImportedLogEntry
    LogEntry <|-- MemberImportUpdatedLogEntry
    LogEntry <|-- MemberImportedLogEntry
    LogEntry <|-- SubscriptionImportUpdatedLogEntry
    LogEntry <|-- SubscriptionImportedLogEntry
```
