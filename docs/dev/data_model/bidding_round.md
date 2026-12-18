# bidding_round

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [Bid](#bid), [BiddingRound](#biddinground), [BiddingRoundCreatedSubscription](#biddingroundcreatedsubscription), [BiddingRoundMemberResetLogEntry](#biddingroundmemberresetlogentry), [BiddingRoundMemberSoliChange](#biddingroundmembersolichange), [BiddingRoundProductPrice](#biddingroundproductprice)

## References between apps

References to:

- [log](log.md): inherits 1
- [solidarity_contribution](solidarity_contribution.md): CASCADE 1, SET_NULL 1
- [wirgarten](wirgarten.md): CASCADE 7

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
        BooleanField update_existing_contracts
        DateTimeField average_bid_locked_at
        DecimalField locked_bid_range_position
        DecimalField locked_bidder_average_factor
        DecimalField locked_average_bid_rounding
        DecimalField locked_surcharge_percent
        BooleanField locked_surcharge_on_bids
        BooleanField locked_surcharge_on_average
        DateTimeField start_at
        DateTimeField end_at
        DateTimeField contracts_created_at
    }
    BiddingRoundCreatedSubscription {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey round FK
        ForeignKey subscription FK
        DecimalField monthly_price_per_share
        BooleanField is_bidder_contract
    }
    BiddingRoundMemberResetLogEntry {
        OneToOneField logentry_ptr PK
        CharField round_name
        PositiveIntegerField subscriptions_deleted
        BooleanField contribution_reverted
        TextField reason
    }
    BiddingRoundMemberSoliChange {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey round FK
        ForeignKey member FK
        ForeignKey previous_contribution FK
        DateField previous_end_date
        DateField previous_cancellation_ts
        ForeignKey created_contribution FK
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
    LogEntry ||--o| BiddingRoundMemberResetLogEntry : "logentry_ptr CASCADE"
    BiddingRound ||--o{ BiddingRoundMemberSoliChange : "round CASCADE"
    Member ||--o{ BiddingRoundMemberSoliChange : "member CASCADE"
    SolidarityContribution |o--o{ BiddingRoundMemberSoliChange : "previous_contribution SET_NULL"
    SolidarityContribution ||--o{ BiddingRoundMemberSoliChange : "created_contribution CASCADE"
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
        +BooleanField update_existing_contracts
        +DateTimeField average_bid_locked_at
        +DecimalField locked_bid_range_position
        +DecimalField locked_bidder_average_factor
        +DecimalField locked_average_bid_rounding
        +DecimalField locked_surcharge_percent
        +BooleanField locked_surcharge_on_bids
        +BooleanField locked_surcharge_on_average
        +DateTimeField start_at
        +DateTimeField end_at
        +DateTimeField contracts_created_at
    }
    class BiddingRoundCreatedSubscription {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey round
        +ForeignKey subscription
        +DecimalField monthly_price_per_share
        +BooleanField is_bidder_contract
    }
    class BiddingRoundMemberResetLogEntry {
        +CharField round_name
        +PositiveIntegerField subscriptions_deleted
        +BooleanField contribution_reverted
        +TextField reason
    }
    class BiddingRoundMemberSoliChange {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey round
        +ForeignKey member
        +ForeignKey previous_contribution
        +DateField previous_end_date
        +DateField previous_cancellation_ts
        +ForeignKey created_contribution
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
    LogEntry <|-- BiddingRoundMemberResetLogEntry
    BiddingRoundMemberSoliChange "*" --> "1" BiddingRound : round CASCADE
    BiddingRoundMemberSoliChange "*" --> "1" Member : member CASCADE
    BiddingRoundMemberSoliChange "*" --> "0..1" SolidarityContribution : previous_contribution SET_NULL
    BiddingRoundMemberSoliChange "*" --> "1" SolidarityContribution : created_contribution CASCADE
    BiddingRoundProductPrice "*" --> "1" BiddingRound : round CASCADE
    BiddingRoundProductPrice "*" --> "1" Product : product CASCADE
    click Bid href "#bid"
    click BiddingRound href "#biddinground"
    click BiddingRoundCreatedSubscription href "#biddingroundcreatedsubscription"
    click BiddingRoundMemberResetLogEntry href "#biddingroundmemberresetlogentry"
    click BiddingRoundMemberSoliChange href "#biddingroundmembersolichange"
    click BiddingRoundProductPrice href "#biddingroundproductprice"
    click GrowingPeriod href "../wirgarten/#growingperiod"
    click LogEntry href "../log/#logentry"
    click Member href "../wirgarten/#member"
    click Product href "../wirgarten/#product"
    click ProductType href "../wirgarten/#producttype"
    click SolidarityContribution href "../solidarity_contribution/#solidaritycontribution"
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
| [BiddingRoundMemberSoliChange](#biddingroundmembersolichange) | round | CASCADE |
| [BiddingRoundProductPrice](#biddingroundproductprice) | round | CASCADE |
| [wirgarten.OrderFeedback](wirgarten.md#orderfeedback) | bidding_round | CASCADE |

### BiddingRoundCreatedSubscription

| Field | References | Kind |
|---|---|---|
| round | [BiddingRound](#biddinground) | CASCADE |
| subscription | [wirgarten.Subscription](wirgarten.md#subscription) | CASCADE |

Not referenced by other models.

### BiddingRoundMemberResetLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### BiddingRoundMemberSoliChange

| Field | References | Kind |
|---|---|---|
| round | [BiddingRound](#biddinground) | CASCADE |
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |
| previous_contribution | [solidarity_contribution.SolidarityContribution](solidarity_contribution.md#solidaritycontribution) | SET_NULL |
| created_contribution | [solidarity_contribution.SolidarityContribution](solidarity_contribution.md#solidaritycontribution) | CASCADE |

Not referenced by other models.

### BiddingRoundProductPrice

| Field | References | Kind |
|---|---|---|
| round | [BiddingRound](#biddinground) | CASCADE |
| product | [wirgarten.Product](wirgarten.md#product) | CASCADE |

Not referenced by other models.
