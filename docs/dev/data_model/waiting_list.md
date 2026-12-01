# waiting_list

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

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
```
