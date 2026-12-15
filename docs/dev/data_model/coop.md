# coop

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [CoopSharesCancelledDuringTrialLogEntry](#coopsharescancelledduringtriallogentry), [CoopSharesCancelledLogEntry](#coopsharescancelledlogentry), [CoopSharesPurchasedLogEntry](#coopsharespurchasedlogentry), [CoopSharesRevokedLogEntry](#coopsharesrevokedlogentry)

## References between apps

References to:

- [log](log.md): inherits 4

Not referenced by other apps.

## Entity relationship diagram

```mermaid
erDiagram
    CoopSharesCancelledDuringTrialLogEntry {
        OneToOneField logentry_ptr PK
        IntegerField nb_shares
        DateField shares_would_have_been_valid_at
    }
    CoopSharesCancelledLogEntry {
        OneToOneField logentry_ptr PK
        IntegerField nb_shares
        DateField cancellation_valid_at
    }
    CoopSharesPurchasedLogEntry {
        OneToOneField logentry_ptr PK
        CharField coop_share_transaction
    }
    CoopSharesRevokedLogEntry {
        OneToOneField logentry_ptr PK
        CharField coop_share_transactions
    }
    LogEntry ||--o| CoopSharesCancelledDuringTrialLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| CoopSharesCancelledLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| CoopSharesPurchasedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| CoopSharesRevokedLogEntry : "logentry_ptr CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class CoopSharesCancelledDuringTrialLogEntry {
        +IntegerField nb_shares
        +DateField shares_would_have_been_valid_at
    }
    class CoopSharesCancelledLogEntry {
        +IntegerField nb_shares
        +DateField cancellation_valid_at
    }
    class CoopSharesPurchasedLogEntry {
        +CharField coop_share_transaction
    }
    class CoopSharesRevokedLogEntry {
        +CharField coop_share_transactions
    }
    LogEntry <|-- CoopSharesCancelledDuringTrialLogEntry
    LogEntry <|-- CoopSharesCancelledLogEntry
    LogEntry <|-- CoopSharesPurchasedLogEntry
    LogEntry <|-- CoopSharesRevokedLogEntry
    click CoopSharesCancelledDuringTrialLogEntry href "#coopsharescancelledduringtriallogentry"
    click CoopSharesCancelledLogEntry href "#coopsharescancelledlogentry"
    click CoopSharesPurchasedLogEntry href "#coopsharespurchasedlogentry"
    click CoopSharesRevokedLogEntry href "#coopsharesrevokedlogentry"
    click LogEntry href "../log/#logentry"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### CoopSharesCancelledDuringTrialLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### CoopSharesCancelledLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### CoopSharesPurchasedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### CoopSharesRevokedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.
