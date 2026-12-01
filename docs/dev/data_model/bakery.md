# bakery

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

## Entity relationship diagram

```mermaid
erDiagram
    AvailableBreadsForDeliveryDay {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        PositiveIntegerField year
        PositiveIntegerField delivery_week
        PositiveIntegerField delivery_day
        ForeignKey bread FK
    }
    Bread {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField name UK
        ForeignKey group FK
        FileField picture
        TextField description
        FloatField weight
        JSONField pieces_per_stove_layer
        BooleanField one_batch_can_be_baked_in_more_than_one_stove
        PositiveIntegerField min_pieces
        PositiveIntegerField max_pieces
        PositiveIntegerField min_remaining_pieces
        PositiveSmallIntegerField max_direct_order_percent
        BooleanField is_active
        ManyToManyField labels
    }
    BreadCapacityPickupLocation {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        PositiveIntegerField year
        PositiveIntegerField delivery_week
        ForeignKey pickup_location FK
        ForeignKey bread FK
        PositiveIntegerField capacity
    }
    BreadContent {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey bread FK
        ForeignKey ingredient FK
        FloatField amount
        PositiveIntegerField sort_order
    }
    BreadDelivery {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        PositiveIntegerField year
        PositiveIntegerField delivery_week
        ForeignKey subscription FK
        PositiveIntegerField slot_number
        ForeignKey bread FK
    }
    BreadGroup {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField name UK
    }
    BreadLabel {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        BooleanField is_active
        CharField name UK
    }
    BreadSpecificsPerDeliveryDay {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        PositiveIntegerField year
        PositiveIntegerField delivery_week
        PositiveIntegerField delivery_day
        ForeignKey bread FK
        PositiveIntegerField min_pieces
        PositiveIntegerField max_pieces
        PositiveIntegerField min_remaining_pieces
        PositiveIntegerField fixed_pieces
        PositiveSmallIntegerField max_direct_order_percent
    }
    BreadsPerPickupLocationPerWeek {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        PositiveIntegerField year
        PositiveIntegerField delivery_week
        ForeignKey pickup_location FK
        ForeignKey bread FK
        PositiveIntegerField count
    }
    BreadsToBakePerWeek {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        PositiveIntegerField year
        PositiveIntegerField delivery_week
        PositiveIntegerField delivery_day
        ForeignKey bread FK
        PositiveIntegerField quantity
        PositiveIntegerField remaining
    }
    Ingredient {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        BooleanField is_active
        CharField name UK
        TextField description
        BooleanField is_organic
    }
    PreferenceSatisfactionLogging {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        PositiveIntegerField year
        PositiveIntegerField delivery_week
        PositiveIntegerField delivery_day
        ForeignKey pickup_location FK
        DecimalField percentage_satisfied
    }
    PreferredBread {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        OneToOneField member FK
        ManyToManyField breads
    }
    StoveSession {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        PositiveIntegerField year
        PositiveIntegerField delivery_week
        PositiveIntegerField delivery_day
        PositiveIntegerField session_number
        PositiveIntegerField layer_number
        ForeignKey bread FK
        PositiveIntegerField quantity
    }
    Bread ||--o{ AvailableBreadsForDeliveryDay : "bread CASCADE"
    BreadGroup |o--o{ Bread : "group SET_NULL"
    Bread }o--o{ BreadLabel : "labels"
    PickupLocation ||--o{ BreadCapacityPickupLocation : "pickup_location CASCADE"
    Bread ||--o{ BreadCapacityPickupLocation : "bread CASCADE"
    Bread ||--o{ BreadContent : "bread CASCADE"
    Ingredient ||--o{ BreadContent : "ingredient PROTECT"
    Subscription ||--o{ BreadDelivery : "subscription CASCADE"
    Bread |o--o{ BreadDelivery : "bread PROTECT"
    Bread ||--o{ BreadSpecificsPerDeliveryDay : "bread CASCADE"
    PickupLocation ||--o{ BreadsPerPickupLocationPerWeek : "pickup_location CASCADE"
    Bread ||--o{ BreadsPerPickupLocationPerWeek : "bread CASCADE"
    Bread ||--o{ BreadsToBakePerWeek : "bread CASCADE"
    PickupLocation ||--o{ PreferenceSatisfactionLogging : "pickup_location CASCADE"
    Member ||--o| PreferredBread : "member CASCADE"
    PreferredBread }o--o{ Bread : "breads"
    Bread |o--o{ StoveSession : "bread CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class AvailableBreadsForDeliveryDay {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +PositiveIntegerField year
        +PositiveIntegerField delivery_week
        +PositiveIntegerField delivery_day
        +ForeignKey bread
    }
    class Bread {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField name
        +ForeignKey group
        +FileField picture
        +TextField description
        +FloatField weight
        +JSONField pieces_per_stove_layer
        +BooleanField one_batch_can_be_baked_in_more_than_one_stove
        +PositiveIntegerField min_pieces
        +PositiveIntegerField max_pieces
        +PositiveIntegerField min_remaining_pieces
        +PositiveSmallIntegerField max_direct_order_percent
        +BooleanField is_active
        +ManyToManyField labels
    }
    class BreadCapacityPickupLocation {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +PositiveIntegerField year
        +PositiveIntegerField delivery_week
        +ForeignKey pickup_location
        +ForeignKey bread
        +PositiveIntegerField capacity
    }
    class BreadContent {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey bread
        +ForeignKey ingredient
        +FloatField amount
        +PositiveIntegerField sort_order
    }
    class BreadDelivery {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +PositiveIntegerField year
        +PositiveIntegerField delivery_week
        +ForeignKey subscription
        +PositiveIntegerField slot_number
        +ForeignKey bread
    }
    class BreadGroup {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField name
    }
    class BreadLabel {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +BooleanField is_active
        +CharField name
    }
    class BreadSpecificsPerDeliveryDay {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +PositiveIntegerField year
        +PositiveIntegerField delivery_week
        +PositiveIntegerField delivery_day
        +ForeignKey bread
        +PositiveIntegerField min_pieces
        +PositiveIntegerField max_pieces
        +PositiveIntegerField min_remaining_pieces
        +PositiveIntegerField fixed_pieces
        +PositiveSmallIntegerField max_direct_order_percent
    }
    class BreadsPerPickupLocationPerWeek {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +PositiveIntegerField year
        +PositiveIntegerField delivery_week
        +ForeignKey pickup_location
        +ForeignKey bread
        +PositiveIntegerField count
    }
    class BreadsToBakePerWeek {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +PositiveIntegerField year
        +PositiveIntegerField delivery_week
        +PositiveIntegerField delivery_day
        +ForeignKey bread
        +PositiveIntegerField quantity
        +PositiveIntegerField remaining
    }
    class Ingredient {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +BooleanField is_active
        +CharField name
        +TextField description
        +BooleanField is_organic
    }
    class PreferenceSatisfactionLogging {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +PositiveIntegerField year
        +PositiveIntegerField delivery_week
        +PositiveIntegerField delivery_day
        +ForeignKey pickup_location
        +DecimalField percentage_satisfied
    }
    class PreferredBread {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +OneToOneField member
        +ManyToManyField breads
    }
    class StoveSession {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +PositiveIntegerField year
        +PositiveIntegerField delivery_week
        +PositiveIntegerField delivery_day
        +PositiveIntegerField session_number
        +PositiveIntegerField layer_number
        +ForeignKey bread
        +PositiveIntegerField quantity
    }
    AvailableBreadsForDeliveryDay "*" --> "1" Bread : bread CASCADE
    Bread "*" --> "0..1" BreadGroup : group SET_NULL
    Bread "*" --> "*" BreadLabel : labels
    BreadCapacityPickupLocation "*" --> "1" PickupLocation : pickup_location CASCADE
    BreadCapacityPickupLocation "*" --> "1" Bread : bread CASCADE
    BreadContent "*" --> "1" Bread : bread CASCADE
    BreadContent "*" --> "1" Ingredient : ingredient PROTECT
    BreadDelivery "*" --> "1" Subscription : subscription CASCADE
    BreadDelivery "*" --> "0..1" Bread : bread PROTECT
    BreadSpecificsPerDeliveryDay "*" --> "1" Bread : bread CASCADE
    BreadsPerPickupLocationPerWeek "*" --> "1" PickupLocation : pickup_location CASCADE
    BreadsPerPickupLocationPerWeek "*" --> "1" Bread : bread CASCADE
    BreadsToBakePerWeek "*" --> "1" Bread : bread CASCADE
    PreferenceSatisfactionLogging "*" --> "1" PickupLocation : pickup_location CASCADE
    PreferredBread "0..1" --> "1" Member : member CASCADE
    PreferredBread "*" --> "*" Bread : breads
    StoveSession "*" --> "0..1" Bread : bread CASCADE
```
