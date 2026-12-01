# pickup_locations

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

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
```
