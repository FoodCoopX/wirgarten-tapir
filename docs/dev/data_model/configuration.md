# configuration

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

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
```
