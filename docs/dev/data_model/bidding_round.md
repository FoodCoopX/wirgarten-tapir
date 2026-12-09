# bidding_round

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

## Entity relationship diagram

```mermaid
erDiagram
    Bid {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey round FK
        ForeignKey member FK
        ForeignKey product FK
        PositiveSmallIntegerField quantity
        DecimalField amount_1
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
        +ForeignKey product
        +PositiveSmallIntegerField quantity
        +DecimalField amount_1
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
```
