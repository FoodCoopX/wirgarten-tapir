# utils

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [CoopSharesImportUpdatedLogEntry](#coopsharesimportupdatedlogentry), [CoopSharesImportedLogEntry](#coopsharesimportedlogentry), [MemberImportUpdatedLogEntry](#memberimportupdatedlogentry), [MemberImportedLogEntry](#memberimportedlogentry), [SubscriptionImportUpdatedLogEntry](#subscriptionimportupdatedlogentry), [SubscriptionImportedLogEntry](#subscriptionimportedlogentry)

## References between apps

References to:

- [log](log.md): inherits 6

Not referenced by other apps.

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
    click CoopSharesImportUpdatedLogEntry href "#coopsharesimportupdatedlogentry"
    click CoopSharesImportedLogEntry href "#coopsharesimportedlogentry"
    click LogEntry href "../log/#logentry"
    click MemberImportUpdatedLogEntry href "#memberimportupdatedlogentry"
    click MemberImportedLogEntry href "#memberimportedlogentry"
    click SubscriptionImportUpdatedLogEntry href "#subscriptionimportupdatedlogentry"
    click SubscriptionImportedLogEntry href "#subscriptionimportedlogentry"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### CoopSharesImportUpdatedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### CoopSharesImportedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### MemberImportUpdatedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### MemberImportedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### SubscriptionImportUpdatedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### SubscriptionImportedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.
