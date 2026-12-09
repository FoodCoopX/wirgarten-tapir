# bestell_wizard

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [ProductTypeAccordionInBestellWizard](#producttypeaccordioninbestellwizard)

## References between apps

References to:

- [wirgarten](wirgarten.md): CASCADE 1

Not referenced by other apps.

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
    click ProductType href "../wirgarten/#producttype"
    click ProductTypeAccordionInBestellWizard href "#producttypeaccordioninbestellwizard"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### ProductTypeAccordionInBestellWizard

| Field | References | Kind |
|---|---|---|
| product_type | [wirgarten.ProductType](wirgarten.md#producttype) | CASCADE |

Not referenced by other models.
