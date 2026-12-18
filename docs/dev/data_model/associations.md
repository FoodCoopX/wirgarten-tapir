# associations

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [AssociationDepositAgreedLogEntry](#associationdepositagreedlogentry), [AssociationDepositTransaction](#associationdeposittransaction), [AssociationMembership](#associationmembership), [AssociationMembershipCreatedLogEntry](#associationmembershipcreatedlogentry), [AssociationMembershipDeletedLogEntry](#associationmembershipdeletedlogentry), [AssociationMembershipType](#associationmembershiptype), [AssociationMembershipTypePrice](#associationmembershiptypeprice), [AssociationMembershipUpdatedLogEntry](#associationmembershipupdatedlogentry)

## References between apps

References to:

- [log](log.md): inherits 4
- [wirgarten](wirgarten.md): CASCADE 2

Referenced by:

- [wirgarten](wirgarten.md): SET_NULL 1

## Entity relationship diagram

```mermaid
erDiagram
    AssociationDepositAgreedLogEntry {
        OneToOneField logentry_ptr PK
        DecimalField amount
    }
    AssociationDepositTransaction {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        CharField transaction_type
        DecimalField amount
        DateField valid_at
    }
    AssociationMembership {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        ForeignKey type FK
        DateField start_date
        DateField end_date
        DateTimeField deposit_agreement_requested_at
        DateTimeField cancellation_ts
        DateTimeField membership_ended_mail_sent_on
    }
    AssociationMembershipCreatedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField values
        CharField type_name
    }
    AssociationMembershipDeletedLogEntry {
        OneToOneField logentry_ptr PK
        CharField type_name
        DateField start_date
        DateField end_date
    }
    AssociationMembershipType {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField name UK
        BooleanField deleted
        TextField description_in_bestell_wizard
        IntegerField order_in_bestell_wizard
        BooleanField hidden_in_bestell_wizard
        BooleanField is_supporting_membership
        CharField tax_category
    }
    AssociationMembershipTypePrice {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey type FK
        DateField valid_from
        DecimalField price
    }
    AssociationMembershipUpdatedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField old_values
        HStoreField new_values
    }
    LogEntry ||--o| AssociationDepositAgreedLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ AssociationDepositTransaction : "member CASCADE"
    Member ||--o{ AssociationMembership : "member CASCADE"
    AssociationMembershipType ||--o{ AssociationMembership : "type PROTECT"
    LogEntry ||--o| AssociationMembershipCreatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| AssociationMembershipDeletedLogEntry : "logentry_ptr CASCADE"
    AssociationMembershipType ||--o{ AssociationMembershipTypePrice : "type CASCADE"
    LogEntry ||--o| AssociationMembershipUpdatedLogEntry : "logentry_ptr CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class AssociationDepositAgreedLogEntry {
        +DecimalField amount
    }
    class AssociationDepositTransaction {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +CharField transaction_type
        +DecimalField amount
        +DateField valid_at
    }
    class AssociationMembership {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +ForeignKey type
        +DateField start_date
        +DateField end_date
        +DateTimeField deposit_agreement_requested_at
        +DateTimeField cancellation_ts
        +DateTimeField membership_ended_mail_sent_on
    }
    class AssociationMembershipCreatedLogEntry {
        +HStoreField values
        +CharField type_name
    }
    class AssociationMembershipDeletedLogEntry {
        +CharField type_name
        +DateField start_date
        +DateField end_date
    }
    class AssociationMembershipType {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField name
        +BooleanField deleted
        +TextField description_in_bestell_wizard
        +IntegerField order_in_bestell_wizard
        +BooleanField hidden_in_bestell_wizard
        +BooleanField is_supporting_membership
        +CharField tax_category
    }
    class AssociationMembershipTypePrice {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey type
        +DateField valid_from
        +DecimalField price
    }
    class AssociationMembershipUpdatedLogEntry {
        +HStoreField old_values
        +HStoreField new_values
    }
    LogEntry <|-- AssociationDepositAgreedLogEntry
    AssociationDepositTransaction "*" --> "1" Member : member CASCADE
    AssociationMembership "*" --> "1" Member : member CASCADE
    AssociationMembership "*" --> "1" AssociationMembershipType : type PROTECT
    LogEntry <|-- AssociationMembershipCreatedLogEntry
    LogEntry <|-- AssociationMembershipDeletedLogEntry
    AssociationMembershipTypePrice "*" --> "1" AssociationMembershipType : type CASCADE
    LogEntry <|-- AssociationMembershipUpdatedLogEntry
    click AssociationDepositAgreedLogEntry href "#associationdepositagreedlogentry"
    click AssociationDepositTransaction href "#associationdeposittransaction"
    click AssociationMembership href "#associationmembership"
    click AssociationMembershipCreatedLogEntry href "#associationmembershipcreatedlogentry"
    click AssociationMembershipDeletedLogEntry href "#associationmembershipdeletedlogentry"
    click AssociationMembershipType href "#associationmembershiptype"
    click AssociationMembershipTypePrice href "#associationmembershiptypeprice"
    click AssociationMembershipUpdatedLogEntry href "#associationmembershipupdatedlogentry"
    click LogEntry href "../log/#logentry"
    click Member href "../wirgarten/#member"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### AssociationDepositAgreedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### AssociationDepositTransaction

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |

| Referenced by | Field | Kind |
|---|---|---|
| [wirgarten.Payment](wirgarten.md#payment) | association_deposit_transaction | SET_NULL |

### AssociationMembership

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |
| type | [AssociationMembershipType](#associationmembershiptype) | PROTECT |

Not referenced by other models.

### AssociationMembershipCreatedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### AssociationMembershipDeletedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.

### AssociationMembershipType

References no other model.

| Referenced by | Field | Kind |
|---|---|---|
| [AssociationMembership](#associationmembership) | type | PROTECT |
| [AssociationMembershipTypePrice](#associationmembershiptypeprice) | type | CASCADE |

### AssociationMembershipTypePrice

| Field | References | Kind |
|---|---|---|
| type | [AssociationMembershipType](#associationmembershiptype) | CASCADE |

Not referenced by other models.

### AssociationMembershipUpdatedLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.
