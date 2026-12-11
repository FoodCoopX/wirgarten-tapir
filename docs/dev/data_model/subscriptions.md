# subscriptions

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [NoticePeriod](#noticeperiod), [SubscriptionChangedLogEntry](#subscriptionchangedlogentry), [SubscriptionPriceChangedLogEntry](#subscriptionpricechangedlogentry), [SubscriptionTrialChangedLogEntry](#subscriptiontrialchangedlogentry), [SubscriptionsRevokedLogEntry](#subscriptionsrevokedlogentry)

## References between apps

References to:

- [log](log.md): inherits 4
- [wirgarten](wirgarten.md): CASCADE 2, SET_NULL 2

Not referenced by other apps.

## Entity relationship diagram

```mermaid
erDiagram
    NoticePeriod {
        BigAutoField id PK
        ForeignKey product_type FK
        ForeignKey growing_period FK
        IntegerField duration
        CharField unit
    }
    SubscriptionChangedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField old_values
        HStoreField new_values
    }
    SubscriptionPriceChangedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField old_values
        HStoreField new_values
        ForeignKey subscription FK
        CharField subscription_formatted
        DecimalField price_before
        DecimalField price_after
    }
    SubscriptionTrialChangedLogEntry {
        OneToOneField logentry_ptr PK
        ForeignKey subscription FK
        CharField subscription_formatted
        BooleanField trial_disabled_before
        BooleanField trial_disabled_after
        DateField trial_end_date_override_before
        DateField trial_end_date_override_after
    }
    SubscriptionsRevokedLogEntry {
        OneToOneField logentry_ptr PK
        CharField subscriptions
    }
    ProductType ||--o{ NoticePeriod : "product_type CASCADE"
    GrowingPeriod ||--o{ NoticePeriod : "growing_period CASCADE"
    LogEntry ||--o| SubscriptionChangedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| SubscriptionPriceChangedLogEntry : "logentry_ptr CASCADE"
    Subscription |o--o{ SubscriptionPriceChangedLogEntry : "subscription SET_NULL"
    LogEntry ||--o| SubscriptionTrialChangedLogEntry : "logentry_ptr CASCADE"
    Subscription |o--o{ SubscriptionTrialChangedLogEntry : "subscription SET_NULL"
    LogEntry ||--o| SubscriptionsRevokedLogEntry : "logentry_ptr CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class NoticePeriod {
        +BigAutoField id
        +ForeignKey product_type
        +ForeignKey growing_period
        +IntegerField duration
        +CharField unit
    }
    class SubscriptionChangedLogEntry {
        +HStoreField old_values
        +HStoreField new_values
    }
    class SubscriptionPriceChangedLogEntry {
        +HStoreField old_values
        +HStoreField new_values
        +ForeignKey subscription
        +CharField subscription_formatted
        +DecimalField price_before
        +DecimalField price_after
    }
    class SubscriptionTrialChangedLogEntry {
        +ForeignKey subscription
        +CharField subscription_formatted
        +BooleanField trial_disabled_before
        +BooleanField trial_disabled_after
        +DateField trial_end_date_override_before
        +DateField trial_end_date_override_after
    }
    class SubscriptionsRevokedLogEntry {
        +CharField subscriptions
    }
    NoticePeriod "*" --> "1" ProductType : product_type CASCADE
    NoticePeriod "*" --> "1" GrowingPeriod : growing_period CASCADE
    LogEntry <|-- SubscriptionChangedLogEntry
    LogEntry <|-- SubscriptionPriceChangedLogEntry
    SubscriptionPriceChangedLogEntry "*" --> "0..1" Subscription : subscription SET_NULL
    LogEntry <|-- SubscriptionTrialChangedLogEntry
    SubscriptionTrialChangedLogEntry "*" --> "0..1" Subscription : subscription SET_NULL
    LogEntry <|-- SubscriptionsRevokedLogEntry
    click GrowingPeriod href "../wirgarten/#growingperiod"
    click LogEntry href "../log/#logentry"
    click NoticePeriod href "#noticeperiod"
    click ProductType href "../wirgarten/#producttype"
    click Subscription href "../wirgarten/#subscription"
    click SubscriptionChangedLogEntry href "#subscriptionchangedlogentry"
    click SubscriptionPriceChangedLogEntry href "#subscriptionpricechangedlogentry"
    click SubscriptionTrialChangedLogEntry href "#subscriptiontrialchangedlogentry"
    click SubscriptionsRevokedLogEntry href "#subscriptionsrevokedlogentry"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### NoticePeriod

| Field | References | Kind |
|---|---|---|
| product_type | [wirgarten.ProductType](wirgarten.md#producttype) | CASCADE |
| growing_period | [wirgarten.GrowingPeriod](wirgarten.md#growingperiod) | CASCADE |

Not referenced by other models.

### SubscriptionChangedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### SubscriptionPriceChangedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |
| subscription | [wirgarten.Subscription](wirgarten.md#subscription) | SET_NULL |

Not referenced by other models.

### SubscriptionTrialChangedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |
| subscription | [wirgarten.Subscription](wirgarten.md#subscription) | SET_NULL |

Not referenced by other models.

### SubscriptionsRevokedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.
