# bakery

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [AvailableBreadsForDeliveryDay](#availablebreadsfordeliveryday), [Bread](#bread), [BreadCapacityPickupLocation](#breadcapacitypickuplocation), [BreadContent](#breadcontent), [BreadDelivery](#breaddelivery), [BreadGroup](#breadgroup), [BreadLabel](#breadlabel), [BreadSpecificsPerDeliveryDay](#breadspecificsperdeliveryday), [BreadsPerPickupLocationPerWeek](#breadsperpickuplocationperweek), [BreadsToBakePerWeek](#breadstobakeperweek), [Ingredient](#ingredient), [PreferenceSatisfactionLogging](#preferencesatisfactionlogging), [PreferredBread](#preferredbread), [StoveSession](#stovesession)

## References between apps

References to:

- [wirgarten](wirgarten.md): CASCADE 5

Not referenced by other apps.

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
        TextField ingredients_text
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
        +TextField ingredients_text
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
    click AvailableBreadsForDeliveryDay href "#availablebreadsfordeliveryday"
    click Bread href "#bread"
    click BreadCapacityPickupLocation href "#breadcapacitypickuplocation"
    click BreadContent href "#breadcontent"
    click BreadDelivery href "#breaddelivery"
    click BreadGroup href "#breadgroup"
    click BreadLabel href "#breadlabel"
    click BreadSpecificsPerDeliveryDay href "#breadspecificsperdeliveryday"
    click BreadsPerPickupLocationPerWeek href "#breadsperpickuplocationperweek"
    click BreadsToBakePerWeek href "#breadstobakeperweek"
    click Ingredient href "#ingredient"
    click Member href "../wirgarten/#member"
    click PickupLocation href "../wirgarten/#pickuplocation"
    click PreferenceSatisfactionLogging href "#preferencesatisfactionlogging"
    click PreferredBread href "#preferredbread"
    click StoveSession href "#stovesession"
    click Subscription href "../wirgarten/#subscription"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### AvailableBreadsForDeliveryDay

| Field | References | Kind |
|---|---|---|
| bread | [Bread](#bread) | CASCADE |

Not referenced by other models.

### Bread

| Field | References | Kind |
|---|---|---|
| group | [BreadGroup](#breadgroup) | SET_NULL |
| labels | [BreadLabel](#breadlabel) | M2M |

| Referenced by | Field | Kind |
|---|---|---|
| [AvailableBreadsForDeliveryDay](#availablebreadsfordeliveryday) | bread | CASCADE |
| [BreadCapacityPickupLocation](#breadcapacitypickuplocation) | bread | CASCADE |
| [BreadContent](#breadcontent) | bread | CASCADE |
| [BreadDelivery](#breaddelivery) | bread | PROTECT |
| [BreadSpecificsPerDeliveryDay](#breadspecificsperdeliveryday) | bread | CASCADE |
| [BreadsPerPickupLocationPerWeek](#breadsperpickuplocationperweek) | bread | CASCADE |
| [BreadsToBakePerWeek](#breadstobakeperweek) | bread | CASCADE |
| [PreferredBread](#preferredbread) | breads | M2M |
| [StoveSession](#stovesession) | bread | CASCADE |

### BreadCapacityPickupLocation

| Field | References | Kind |
|---|---|---|
| pickup_location | [wirgarten.PickupLocation](wirgarten.md#pickuplocation) | CASCADE |
| bread | [Bread](#bread) | CASCADE |

Not referenced by other models.

### BreadContent

| Field | References | Kind |
|---|---|---|
| bread | [Bread](#bread) | CASCADE |
| ingredient | [Ingredient](#ingredient) | PROTECT |

Not referenced by other models.

### BreadDelivery

| Field | References | Kind |
|---|---|---|
| subscription | [wirgarten.Subscription](wirgarten.md#subscription) | CASCADE |
| bread | [Bread](#bread) | PROTECT |

Not referenced by other models.

### BreadGroup

References no other model.

| Referenced by | Field | Kind |
|---|---|---|
| [Bread](#bread) | group | SET_NULL |

### BreadLabel

References no other model.

| Referenced by | Field | Kind |
|---|---|---|
| [Bread](#bread) | labels | M2M |

### BreadSpecificsPerDeliveryDay

| Field | References | Kind |
|---|---|---|
| bread | [Bread](#bread) | CASCADE |

Not referenced by other models.

### BreadsPerPickupLocationPerWeek

| Field | References | Kind |
|---|---|---|
| pickup_location | [wirgarten.PickupLocation](wirgarten.md#pickuplocation) | CASCADE |
| bread | [Bread](#bread) | CASCADE |

Not referenced by other models.

### BreadsToBakePerWeek

| Field | References | Kind |
|---|---|---|
| bread | [Bread](#bread) | CASCADE |

Not referenced by other models.

### Ingredient

References no other model.

| Referenced by | Field | Kind |
|---|---|---|
| [BreadContent](#breadcontent) | ingredient | PROTECT |

### PreferenceSatisfactionLogging

| Field | References | Kind |
|---|---|---|
| pickup_location | [wirgarten.PickupLocation](wirgarten.md#pickuplocation) | CASCADE |

Not referenced by other models.

### PreferredBread

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |
| breads | [Bread](#bread) | M2M |

Not referenced by other models.

### StoveSession

| Field | References | Kind |
|---|---|---|
| bread | [Bread](#bread) | CASCADE |

Not referenced by other models.
