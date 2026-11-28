# log

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

## Entity relationship diagram

```mermaid
erDiagram
    EmailLogEntry {
        OneToOneField logentry_ptr PK
        CharField subject
        BinaryField email_content
    }
    LogEntry {
        AutoField id PK
        DateTimeField created_date "auto_now_add"
        ForeignKey actor FK
        ForeignKey user FK
        ForeignKey log_class_type FK
    }
    TextLogEntry {
        OneToOneField logentry_ptr PK
        TextField text
    }
    LogEntry ||--o| EmailLogEntry : "logentry_ptr CASCADE"
    TapirUser |o--o{ LogEntry : "actor CASCADE"
    TapirUser |o--o{ LogEntry : "user PROTECT"
    ContentType ||--o{ LogEntry : "log_class_type PROTECT"
    LogEntry ||--o| TextLogEntry : "logentry_ptr CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class EmailLogEntry {
        +CharField subject
        +BinaryField email_content
    }
    class LogEntry {
        +AutoField id
        +DateTimeField created_date auto_now_add
        +ForeignKey actor
        +ForeignKey user
        +ForeignKey log_class_type
        +save()
    }
    class TextLogEntry {
        +TextField text
    }
    LogEntry <|-- EmailLogEntry
    LogEntry "*" --> "0..1" TapirUser : actor CASCADE
    LogEntry "*" --> "0..1" TapirUser : user PROTECT
    LogEntry "*" --> "1" ContentType : log_class_type PROTECT
    LogEntry <|-- TextLogEntry
```
