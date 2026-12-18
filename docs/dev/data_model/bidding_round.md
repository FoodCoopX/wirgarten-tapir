# bidding_round

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [Bid](#bid), [BiddingRound](#biddinground), [BiddingRoundCreatedSubscription](#biddingroundcreatedsubscription), [BiddingRoundProductPrice](#biddingroundproductprice)

## References between apps

References to:

- [wirgarten](wirgarten.md): CASCADE 6

Referenced by:

- [wirgarten](wirgarten.md): CASCADE 1

## Entity relationship diagram

```mermaid
erDiagram
    Bid {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey round FK
        ForeignKey member FK
        BooleanField entered_by_admin
        DateTimeField admin_confirmed
        ForeignKey product FK
        PositiveSmallIntegerField quantity
        DecimalField amount_1
        DecimalField amount_2
        DecimalField amount_3
    }
    BiddingRound {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey growing_period FK
        CharField name
        CharField status
        ForeignKey product_type FK
        DecimalField target_amount_per_year
        CharField bidding_procedure
        PositiveSmallIntegerField bid_levels
        BooleanField include_auto_renewed
        DateTimeField average_bid_locked_at
        DecimalField locked_bid_range_position
        DecimalField locked_bidder_average_per_share_per_month
        DecimalField locked_average_bid_offset
        DecimalField locked_surcharge_percent
        BooleanField locked_surcharge_on_bids
        BooleanField locked_surcharge_on_average
        DateTimeField start_at
        DateTimeField end_at
        DateTimeField contracts_created_at
        TextField comment
    }
    BiddingRoundCreatedSubscription {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey round FK
        ForeignKey subscription FK
        DecimalField monthly_price_per_share
        BooleanField is_bidder_contract
        BooleanField was_reused
        PositiveSmallIntegerField original_quantity
    }
    BiddingRoundProductPrice {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey round FK
        ForeignKey product FK
        DecimalField reference_value
        DecimalField min_amount
        DecimalField size
    }
    BiddingRound ||--o{ Bid : "round CASCADE"
    Member ||--o{ Bid : "member CASCADE"
    Product ||--o{ Bid : "product CASCADE"
    GrowingPeriod ||--o{ BiddingRound : "growing_period CASCADE"
    ProductType ||--o{ BiddingRound : "product_type CASCADE"
    BiddingRound ||--o{ BiddingRoundCreatedSubscription : "round CASCADE"
    Subscription ||--o{ BiddingRoundCreatedSubscription : "subscription CASCADE"
    BiddingRound ||--o{ BiddingRoundProductPrice : "round CASCADE"
    Product ||--o{ BiddingRoundProductPrice : "product CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class Bid {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey round
        +ForeignKey member
        +BooleanField entered_by_admin
        +DateTimeField admin_confirmed
        +ForeignKey product
        +PositiveSmallIntegerField quantity
        +DecimalField amount_1
        +DecimalField amount_2
        +DecimalField amount_3
    }
    class BiddingRound {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey growing_period
        +CharField name
        +CharField status
        +ForeignKey product_type
        +DecimalField target_amount_per_year
        +CharField bidding_procedure
        +PositiveSmallIntegerField bid_levels
        +BooleanField include_auto_renewed
        +DateTimeField average_bid_locked_at
        +DecimalField locked_bid_range_position
        +DecimalField locked_bidder_average_per_share_per_month
        +DecimalField locked_average_bid_offset
        +DecimalField locked_surcharge_percent
        +BooleanField locked_surcharge_on_bids
        +BooleanField locked_surcharge_on_average
        +DateTimeField start_at
        +DateTimeField end_at
        +DateTimeField contracts_created_at
        +TextField comment
    }
    class BiddingRoundCreatedSubscription {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey round
        +ForeignKey subscription
        +DecimalField monthly_price_per_share
        +BooleanField is_bidder_contract
        +BooleanField was_reused
        +PositiveSmallIntegerField original_quantity
    }
    class BiddingRoundProductPrice {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey round
        +ForeignKey product
        +DecimalField reference_value
        +DecimalField min_amount
        +DecimalField size
    }
    Bid "*" --> "1" BiddingRound : round CASCADE
    Bid "*" --> "1" Member : member CASCADE
    Bid "*" --> "1" Product : product CASCADE
    BiddingRound "*" --> "1" GrowingPeriod : growing_period CASCADE
    BiddingRound "*" --> "1" ProductType : product_type CASCADE
    BiddingRoundCreatedSubscription "*" --> "1" BiddingRound : round CASCADE
    BiddingRoundCreatedSubscription "*" --> "1" Subscription : subscription CASCADE
    BiddingRoundProductPrice "*" --> "1" BiddingRound : round CASCADE
    BiddingRoundProductPrice "*" --> "1" Product : product CASCADE
    click Bid href "#bid"
    click BiddingRound href "#biddinground"
    click BiddingRoundCreatedSubscription href "#biddingroundcreatedsubscription"
    click BiddingRoundProductPrice href "#biddingroundproductprice"
    click GrowingPeriod href "../wirgarten/#growingperiod"
    click Member href "../wirgarten/#member"
    click Product href "../wirgarten/#product"
    click ProductType href "../wirgarten/#producttype"
    click Subscription href "../wirgarten/#subscription"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### Bid

| Field | References | Kind |
|---|---|---|
| round | [BiddingRound](#biddinground) | CASCADE |
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |
| product | [wirgarten.Product](wirgarten.md#product) | CASCADE |

Not referenced by other models.

### BiddingRound

| Field | References | Kind |
|---|---|---|
| growing_period | [wirgarten.GrowingPeriod](wirgarten.md#growingperiod) | CASCADE |
| product_type | [wirgarten.ProductType](wirgarten.md#producttype) | CASCADE |

| Referenced by | Field | Kind |
|---|---|---|
| [Bid](#bid) | round | CASCADE |
| [BiddingRoundCreatedSubscription](#biddingroundcreatedsubscription) | round | CASCADE |
| [BiddingRoundProductPrice](#biddingroundproductprice) | round | CASCADE |
| [wirgarten.OrderFeedback](wirgarten.md#orderfeedback) | bidding_round | CASCADE |

### BiddingRoundCreatedSubscription

| Field | References | Kind |
|---|---|---|
| round | [BiddingRound](#biddinground) | CASCADE |
| subscription | [wirgarten.Subscription](wirgarten.md#subscription) | CASCADE |

Not referenced by other models.

### BiddingRoundProductPrice

| Field | References | Kind |
|---|---|---|
| round | [BiddingRound](#biddinground) | CASCADE |
| product | [wirgarten.Product](wirgarten.md#product) | CASCADE |

Not referenced by other models.
