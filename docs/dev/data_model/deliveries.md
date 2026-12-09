# deliveries

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [CustomCycleScheduledDeliveryWeek](#customcyclescheduleddeliveryweek), [DeliveryDayAdjustment](#deliverydayadjustment), [DeliveryDonation](#deliverydonation), [DeliveryDonationCancelledLogEntry](#deliverydonationcancelledlogentry), [DeliveryDonationUsedLogEntry](#deliverydonationusedlogentry), [Joker](#joker), [JokerCancelledLogEntry](#jokercancelledlogentry), [JokerUsedLogEntry](#jokerusedlogentry)

## References between apps

References to:

- [log](log.md): inherits 4
- [wirgarten](wirgarten.md): CASCADE 5

Referenced by:

- [payments](payments.md): PROTECT 1

## Entity relationship diagram

```mermaid
erDiagram
    CustomCycleScheduledDeliveryWeek {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey product_type FK
        ForeignKey growing_period FK
        IntegerField calendar_week
    }
    DeliveryDayAdjustment {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey growing_period FK
        IntegerField calendar_week
        IntegerField adjusted_weekday
    }
    DeliveryDonation {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        DateField date
    }
    DeliveryDonationCancelledLogEntry {
        OneToOneField logentry_ptr PK
        DateField date
    }
    DeliveryDonationUsedLogEntry {
        OneToOneField logentry_ptr PK
        ForeignKey delivery_donation FK
        DateField date
    }
    Joker {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        DateField date
    }
    JokerCancelledLogEntry {
        OneToOneField logentry_ptr PK
        DateField date
    }
    JokerUsedLogEntry {
        OneToOneField logentry_ptr PK
        ForeignKey joker FK
        DateField date
    }
    ProductType ||--o{ CustomCycleScheduledDeliveryWeek : "product_type CASCADE"
    GrowingPeriod ||--o{ CustomCycleScheduledDeliveryWeek : "growing_period CASCADE"
    GrowingPeriod ||--o{ DeliveryDayAdjustment : "growing_period CASCADE"
    Member ||--o{ DeliveryDonation : "member CASCADE"
    LogEntry ||--o| DeliveryDonationCancelledLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| DeliveryDonationUsedLogEntry : "logentry_ptr CASCADE"
    DeliveryDonation |o--o{ DeliveryDonationUsedLogEntry : "delivery_donation SET_NULL"
    Member ||--o{ Joker : "member CASCADE"
    LogEntry ||--o| JokerCancelledLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| JokerUsedLogEntry : "logentry_ptr CASCADE"
    Joker |o--o{ JokerUsedLogEntry : "joker SET_NULL"
```

## Class diagram

```mermaid
classDiagram
    class CustomCycleScheduledDeliveryWeek {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey product_type
        +ForeignKey growing_period
        +IntegerField calendar_week
    }
    class DeliveryDayAdjustment {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey growing_period
        +IntegerField calendar_week
        +IntegerField adjusted_weekday
    }
    class DeliveryDonation {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +DateField date
    }
    class DeliveryDonationCancelledLogEntry {
        +DateField date
    }
    class DeliveryDonationUsedLogEntry {
        +ForeignKey delivery_donation
        +DateField date
    }
    class Joker {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +DateField date
    }
    class JokerCancelledLogEntry {
        +DateField date
    }
    class JokerUsedLogEntry {
        +ForeignKey joker
        +DateField date
    }
    CustomCycleScheduledDeliveryWeek "*" --> "1" ProductType : product_type CASCADE
    CustomCycleScheduledDeliveryWeek "*" --> "1" GrowingPeriod : growing_period CASCADE
    DeliveryDayAdjustment "*" --> "1" GrowingPeriod : growing_period CASCADE
    DeliveryDonation "*" --> "1" Member : member CASCADE
    LogEntry <|-- DeliveryDonationCancelledLogEntry
    LogEntry <|-- DeliveryDonationUsedLogEntry
    DeliveryDonationUsedLogEntry "*" --> "0..1" DeliveryDonation : delivery_donation SET_NULL
    Joker "*" --> "1" Member : member CASCADE
    LogEntry <|-- JokerCancelledLogEntry
    LogEntry <|-- JokerUsedLogEntry
    JokerUsedLogEntry "*" --> "0..1" Joker : joker SET_NULL
    click CustomCycleScheduledDeliveryWeek href "#customcyclescheduleddeliveryweek"
    click DeliveryDayAdjustment href "#deliverydayadjustment"
    click DeliveryDonation href "#deliverydonation"
    click DeliveryDonationCancelledLogEntry href "#deliverydonationcancelledlogentry"
    click DeliveryDonationUsedLogEntry href "#deliverydonationusedlogentry"
    click GrowingPeriod href "../wirgarten/#growingperiod"
    click Joker href "#joker"
    click JokerCancelledLogEntry href "#jokercancelledlogentry"
    click JokerUsedLogEntry href "#jokerusedlogentry"
    click LogEntry href "../log/#logentry"
    click Member href "../wirgarten/#member"
    click ProductType href "../wirgarten/#producttype"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### CustomCycleScheduledDeliveryWeek

| Field | References | Kind |
|---|---|---|
| product_type | [wirgarten.ProductType](wirgarten.md#producttype) | CASCADE |
| growing_period | [wirgarten.GrowingPeriod](wirgarten.md#growingperiod) | CASCADE |

Not referenced by other models.

### DeliveryDayAdjustment

| Field | References | Kind |
|---|---|---|
| growing_period | [wirgarten.GrowingPeriod](wirgarten.md#growingperiod) | CASCADE |

Not referenced by other models.

### DeliveryDonation

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |

| Referenced by | Field | Kind |
|---|---|---|
| [DeliveryDonationUsedLogEntry](#deliverydonationusedlogentry) | delivery_donation | SET_NULL |

### DeliveryDonationCancelledLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### DeliveryDonationUsedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |
| delivery_donation | [DeliveryDonation](#deliverydonation) | SET_NULL |

Not referenced by other models.

### Joker

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |

| Referenced by | Field | Kind |
|---|---|---|
| [JokerUsedLogEntry](#jokerusedlogentry) | joker | SET_NULL |
| [payments.MemberCredit](payments.md#membercredit) | joker | PROTECT |

### JokerCancelledLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### JokerUsedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |
| joker | [Joker](#joker) | SET_NULL |

Not referenced by other models.
