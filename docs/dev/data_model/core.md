# core

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [DatabaseWriteTest](#databasewritetest), [MailingListTemplate](#mailinglisttemplate)

## References between apps

No references to other apps.

Not referenced by other apps.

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
    click DatabaseWriteTest href "#databasewritetest"
    click MailingListTemplate href "#mailinglisttemplate"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### DatabaseWriteTest

References no other model.

Not referenced by other models.

### MailingListTemplate

References no other model.

Not referenced by other models.
