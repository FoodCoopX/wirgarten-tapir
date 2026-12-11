# configuration

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [TapirParameter](#tapirparameter)

## References between apps

No references to other apps.

Not referenced by other apps.

## Entity relationship diagram

```mermaid
erDiagram
    TapirParameter {
        CharField key PK
        CharField label
        CharField description
        CharField category
        CharField datatype
        IntegerField order_priority
        CharField value
        BooleanField enabled
        BooleanField debug
    }
```

## Class diagram

```mermaid
classDiagram
    class TapirParameter {
        +CharField key
        +CharField label
        +CharField description
        +CharField category
        +CharField datatype
        +IntegerField order_priority
        +CharField value
        +BooleanField enabled
        +BooleanField debug
    }
    click TapirParameter href "#tapirparameter"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### TapirParameter

References no other model.

Not referenced by other models.
