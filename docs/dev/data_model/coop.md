# coop

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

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
```
