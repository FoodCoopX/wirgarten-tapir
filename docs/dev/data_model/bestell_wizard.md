# bestell_wizard

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

## Entity relationship diagram

```mermaid
erDiagram
    ProductTypeAccordionInBestellWizard {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey product_type FK
        CharField title
        TextField description
        IntegerField order
    }
    ProductType ||--o{ ProductTypeAccordionInBestellWizard : "product_type CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class ProductTypeAccordionInBestellWizard {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey product_type
        +CharField title
        +TextField description
        +IntegerField order
    }
    ProductTypeAccordionInBestellWizard "*" --> "1" ProductType : product_type CASCADE
```
