# waiting_list

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [WaitingListChangeConfirmedLogEntry](#waitinglistchangeconfirmedlogentry)

## References between apps

References to:

- [log](log.md): inherits 1

Not referenced by other apps.

## Entity relationship diagram

```mermaid
erDiagram
    WaitingListChangeConfirmedLogEntry {
        OneToOneField logentry_ptr PK
    }
    LogEntry ||--o| WaitingListChangeConfirmedLogEntry : "logentry_ptr CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class WaitingListChangeConfirmedLogEntry
    LogEntry <|-- WaitingListChangeConfirmedLogEntry
    click LogEntry href "../log/#logentry"
    click WaitingListChangeConfirmedLogEntry href "#waitinglistchangeconfirmedlogentry"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### WaitingListChangeConfirmedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.
