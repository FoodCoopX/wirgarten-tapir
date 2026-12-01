# core

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

## Entity relationship diagram

```mermaid
erDiagram
    DatabaseWriteTest {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
    }
    MailingListTemplate {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField template_name
        CharField list_id
        TextField text
    }
```

## Class diagram

```mermaid
classDiagram
    class DatabaseWriteTest {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
    }
    class MailingListTemplate {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField template_name
        +CharField list_id
        +TextField text
    }
```
