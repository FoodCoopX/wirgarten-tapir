# pickup_locations

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [MemberDeliveryAddressChangedLogEntry](#memberdeliveryaddresschangedlogentry), [PickupLocationBasketCapacity](#pickuplocationbasketcapacity), [PickupLocationChangedLogEntry](#pickuplocationchangedlogentry), [PickupLocationDeliveryCharge](#pickuplocationdeliverycharge), [ProductBasketSizeEquivalence](#productbasketsizeequivalence)

## References between apps

References to:

- [log](log.md): inherits 2
- [wirgarten](wirgarten.md): CASCADE 3

Not referenced by other apps.

## Entity relationship diagram

```mermaid
erDiagram
    MemberDeliveryAddressChangedLogEntry {
        OneToOneField logentry_ptr PK
        CharField old_address
        CharField new_address
    }
    PickupLocationBasketCapacity {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField basket_size_name
        ForeignKey pickup_location FK
        PositiveIntegerField capacity
    }
    PickupLocationChangedLogEntry {
        OneToOneField logentry_ptr PK
        CharField new_pickup_location_name
        CharField old_pickup_location_name
        DateField valid_from
    }
    PickupLocationDeliveryCharge {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey pickup_location FK
        DecimalField amount
        DateField valid_from
    }
    ProductBasketSizeEquivalence {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField basket_size_name
        ForeignKey product FK
        PositiveIntegerField quantity
    }
    LogEntry ||--o| MemberDeliveryAddressChangedLogEntry : "logentry_ptr CASCADE"
    PickupLocation ||--o{ PickupLocationBasketCapacity : "pickup_location CASCADE"
    LogEntry ||--o| PickupLocationChangedLogEntry : "logentry_ptr CASCADE"
    PickupLocation ||--o{ PickupLocationDeliveryCharge : "pickup_location CASCADE"
    Product ||--o{ ProductBasketSizeEquivalence : "product CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class MemberDeliveryAddressChangedLogEntry {
        +CharField old_address
        +CharField new_address
    }
    class PickupLocationBasketCapacity {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField basket_size_name
        +ForeignKey pickup_location
        +PositiveIntegerField capacity
    }
    class PickupLocationChangedLogEntry {
        +CharField new_pickup_location_name
        +CharField old_pickup_location_name
        +DateField valid_from
    }
    class PickupLocationDeliveryCharge {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey pickup_location
        +DecimalField amount
        +DateField valid_from
    }
    class ProductBasketSizeEquivalence {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField basket_size_name
        +ForeignKey product
        +PositiveIntegerField quantity
    }
    LogEntry <|-- MemberDeliveryAddressChangedLogEntry
    PickupLocationBasketCapacity "*" --> "1" PickupLocation : pickup_location CASCADE
    LogEntry <|-- PickupLocationChangedLogEntry
    PickupLocationDeliveryCharge "*" --> "1" PickupLocation : pickup_location CASCADE
    ProductBasketSizeEquivalence "*" --> "1" Product : product CASCADE
    click LogEntry href "../log/#logentry"
    click MemberDeliveryAddressChangedLogEntry href "#memberdeliveryaddresschangedlogentry"
    click PickupLocation href "../wirgarten/#pickuplocation"
    click PickupLocationBasketCapacity href "#pickuplocationbasketcapacity"
    click PickupLocationChangedLogEntry href "#pickuplocationchangedlogentry"
    click PickupLocationDeliveryCharge href "#pickuplocationdeliverycharge"
    click Product href "../wirgarten/#product"
    click ProductBasketSizeEquivalence href "#productbasketsizeequivalence"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### MemberDeliveryAddressChangedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### PickupLocationBasketCapacity

| Field | References | Kind |
|---|---|---|
| pickup_location | [wirgarten.PickupLocation](wirgarten.md#pickuplocation) | CASCADE |

Not referenced by other models.

### PickupLocationChangedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### PickupLocationDeliveryCharge

| Field | References | Kind |
|---|---|---|
| pickup_location | [wirgarten.PickupLocation](wirgarten.md#pickuplocation) | CASCADE |

Not referenced by other models.

### ProductBasketSizeEquivalence

| Field | References | Kind |
|---|---|---|
| product | [wirgarten.Product](wirgarten.md#product) | CASCADE |

Not referenced by other models.
