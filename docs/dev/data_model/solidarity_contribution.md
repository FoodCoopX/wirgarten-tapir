# solidarity_contribution

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [SolidarityContribution](#solidaritycontribution), [SolidarityContributionChangedLogEntry](#solidaritycontributionchangedlogentry)

## References between apps

References to:

- [log](log.md): inherits 1
- [wirgarten](wirgarten.md): CASCADE 1

Referenced by:

- [bidding_round](bidding_round.md): CASCADE 1, SET_NULL 1

## Entity relationship diagram

```mermaid
erDiagram
    SolidarityContribution {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        DateTimeField admin_confirmed
        DateTimeField auto_confirmed
        ForeignKey member FK
        DecimalField amount
        DateField start_date
        DateField end_date
        BooleanField trial_disabled
        DateField trial_end_date_override
        DateField cancellation_ts
    }
    SolidarityContributionChangedLogEntry {
        OneToOneField logentry_ptr PK
        DecimalField old_contribution_amount
        DateField old_contribution_end_date
        DecimalField new_contribution_amount
        DateField new_contribution_start_date
        ForeignKey old_contribution FK
        ForeignKey new_contribution FK
    }
    Member ||--o{ SolidarityContribution : "member CASCADE"
    LogEntry ||--o| SolidarityContributionChangedLogEntry : "logentry_ptr CASCADE"
    SolidarityContribution |o--o{ SolidarityContributionChangedLogEntry : "old_contribution SET_NULL"
    SolidarityContribution |o--o{ SolidarityContributionChangedLogEntry : "new_contribution SET_NULL"
```

## Class diagram

```mermaid
classDiagram
    class SolidarityContribution {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +DateTimeField admin_confirmed
        +DateTimeField auto_confirmed
        +ForeignKey member
        +DecimalField amount
        +DateField start_date
        +DateField end_date
        +BooleanField trial_disabled
        +DateField trial_end_date_override
        +DateField cancellation_ts
    }
    class SolidarityContributionChangedLogEntry {
        +DecimalField old_contribution_amount
        +DateField old_contribution_end_date
        +DecimalField new_contribution_amount
        +DateField new_contribution_start_date
        +ForeignKey old_contribution
        +ForeignKey new_contribution
    }
    SolidarityContribution "*" --> "1" Member : member CASCADE
    LogEntry <|-- SolidarityContributionChangedLogEntry
    SolidarityContributionChangedLogEntry "*" --> "0..1" SolidarityContribution : old_contribution SET_NULL
    SolidarityContributionChangedLogEntry "*" --> "0..1" SolidarityContribution : new_contribution SET_NULL
    click LogEntry href "../log/#logentry"
    click Member href "../wirgarten/#member"
    click SolidarityContribution href "#solidaritycontribution"
    click SolidarityContributionChangedLogEntry href "#solidaritycontributionchangedlogentry"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### SolidarityContribution

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |

| Referenced by | Field | Kind |
|---|---|---|
| [bidding_round.BiddingRoundMemberSoliChange](bidding_round.md#biddingroundmembersolichange) | created_contribution | CASCADE |
| [bidding_round.BiddingRoundMemberSoliChange](bidding_round.md#biddingroundmembersolichange) | previous_contribution | SET_NULL |
| [SolidarityContributionChangedLogEntry](#solidaritycontributionchangedlogentry) | new_contribution | SET_NULL |
| [SolidarityContributionChangedLogEntry](#solidaritycontributionchangedlogentry) | old_contribution | SET_NULL |

### SolidarityContributionChangedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |
| old_contribution | [SolidarityContribution](#solidaritycontribution) | SET_NULL |
| new_contribution | [SolidarityContribution](#solidaritycontribution) | SET_NULL |

Not referenced by other models.
