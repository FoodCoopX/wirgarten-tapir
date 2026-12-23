# log

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [EmailLogEntry](#emaillogentry), [LogEntry](#logentry), [TextLogEntry](#textlogentry)

## References between apps

References to:

- [accounts](accounts.md): CASCADE 1, PROTECT 1

Referenced by:

- [accounts](accounts.md): inherits 1
- [associations](associations.md): inherits 4
- [bidding_round](bidding_round.md): inherits 1
- [coop](coop.md): inherits 4
- [deliveries](deliveries.md): inherits 4
- [invoice](invoice.md): inherits 3
- [payments](payments.md): inherits 6
- [pickup_locations](pickup_locations.md): inherits 2
- [solidarity_contribution](solidarity_contribution.md): inherits 1
- [subscriptions](subscriptions.md): inherits 4
- [utils](utils.md): inherits 6
- [waiting_list](waiting_list.md): inherits 1
- [wirgarten](wirgarten.md): inherits 9

## Entity relationship diagram

```mermaid
erDiagram
    EmailLogEntry {
        OneToOneField logentry_ptr PK
        CharField subject
        BinaryField email_content
    }
    LogEntry {
        AutoField id PK
        DateTimeField created_date "auto_now_add"
        ForeignKey actor FK
        ForeignKey user FK
        ForeignKey log_class_type FK
    }
    TextLogEntry {
        OneToOneField logentry_ptr PK
        TextField text
    }
    LogEntry ||--o| EmailLogEntry : "logentry_ptr CASCADE"
    TapirUser |o--o{ LogEntry : "actor CASCADE"
    TapirUser |o--o{ LogEntry : "user PROTECT"
    ContentType ||--o{ LogEntry : "log_class_type PROTECT"
    LogEntry ||--o| TextLogEntry : "logentry_ptr CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class EmailLogEntry {
        +CharField subject
        +BinaryField email_content
    }
    class LogEntry {
        +AutoField id
        +DateTimeField created_date auto_now_add
        +ForeignKey actor
        +ForeignKey user
        +ForeignKey log_class_type
        +save()
    }
    class TextLogEntry {
        +TextField text
    }
    LogEntry <|-- EmailLogEntry
    LogEntry "*" --> "0..1" TapirUser : actor CASCADE
    LogEntry "*" --> "0..1" TapirUser : user PROTECT
    LogEntry "*" --> "1" ContentType : log_class_type PROTECT
    LogEntry <|-- TextLogEntry
    click EmailLogEntry href "#emaillogentry"
    click LogEntry href "#logentry"
    click TapirUser href "../accounts/#tapiruser"
    click TextLogEntry href "#textlogentry"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### EmailLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [LogEntry](#logentry) | inherits |

Not referenced by other models.

### LogEntry

| Field | References | Kind |
|---|---|---|
| actor | [accounts.TapirUser](accounts.md#tapiruser) | CASCADE |
| user | [accounts.TapirUser](accounts.md#tapiruser) | PROTECT |
| log_class_type | contenttypes.ContentType | PROTECT |

| Referenced by | Field | Kind |
|---|---|---|
| [accounts.UpdateTapirUserLogEntry](accounts.md#updatetapiruserlogentry) | logentry_ptr | inherits |
| [associations.AssociationDepositAgreedLogEntry](associations.md#associationdepositagreedlogentry) | logentry_ptr | inherits |
| [associations.AssociationMembershipCreatedLogEntry](associations.md#associationmembershipcreatedlogentry) | logentry_ptr | inherits |
| [associations.AssociationMembershipDeletedLogEntry](associations.md#associationmembershipdeletedlogentry) | logentry_ptr | inherits |
| [associations.AssociationMembershipUpdatedLogEntry](associations.md#associationmembershipupdatedlogentry) | logentry_ptr | inherits |
| [bidding_round.BiddingRoundMemberResetLogEntry](bidding_round.md#biddingroundmemberresetlogentry) | logentry_ptr | inherits |
| [coop.CoopSharesCancelledDuringTrialLogEntry](coop.md#coopsharescancelledduringtriallogentry) | logentry_ptr | inherits |
| [coop.CoopSharesCancelledLogEntry](coop.md#coopsharescancelledlogentry) | logentry_ptr | inherits |
| [coop.CoopSharesPurchasedLogEntry](coop.md#coopsharespurchasedlogentry) | logentry_ptr | inherits |
| [coop.CoopSharesRevokedLogEntry](coop.md#coopsharesrevokedlogentry) | logentry_ptr | inherits |
| [deliveries.DeliveryDonationCancelledLogEntry](deliveries.md#deliverydonationcancelledlogentry) | logentry_ptr | inherits |
| [deliveries.DeliveryDonationUsedLogEntry](deliveries.md#deliverydonationusedlogentry) | logentry_ptr | inherits |
| [deliveries.JokerCancelledLogEntry](deliveries.md#jokercancelledlogentry) | logentry_ptr | inherits |
| [deliveries.JokerUsedLogEntry](deliveries.md#jokerusedlogentry) | logentry_ptr | inherits |
| [invoice.InvoiceCancelledLogEntry](invoice.md#invoicecancelledlogentry) | logentry_ptr | inherits |
| [invoice.InvoiceCreatedLogEntry](invoice.md#invoicecreatedlogentry) | logentry_ptr | inherits |
| [invoice.InvoiceDeletedLogEntry](invoice.md#invoicedeletedlogentry) | logentry_ptr | inherits |
| [EmailLogEntry](#emaillogentry) | logentry_ptr | inherits |
| [TextLogEntry](#textlogentry) | logentry_ptr | inherits |
| [payments.MemberCreditCreatedLogEntry](payments.md#membercreditcreatedlogentry) | logentry_ptr | inherits |
| [payments.MemberCreditSettledLogEntry](payments.md#membercreditsettledlogentry) | logentry_ptr | inherits |
| [payments.MemberPaymentRhythmChangeLogEntry](payments.md#memberpaymentrhythmchangelogentry) | logentry_ptr | inherits |
| [payments.PaymentExportExclusionPeriodCreatedLogEntry](payments.md#paymentexportexclusionperiodcreatedlogentry) | logentry_ptr | inherits |
| [payments.PaymentExportExclusionPeriodDeletedLogEntry](payments.md#paymentexportexclusionperioddeletedlogentry) | logentry_ptr | inherits |
| [payments.PaymentExportExclusionPeriodUpdatedLogEntry](payments.md#paymentexportexclusionperiodupdatedlogentry) | logentry_ptr | inherits |
| [pickup_locations.MemberDeliveryAddressChangedLogEntry](pickup_locations.md#memberdeliveryaddresschangedlogentry) | logentry_ptr | inherits |
| [pickup_locations.PickupLocationChangedLogEntry](pickup_locations.md#pickuplocationchangedlogentry) | logentry_ptr | inherits |
| [solidarity_contribution.SolidarityContributionChangedLogEntry](solidarity_contribution.md#solidaritycontributionchangedlogentry) | logentry_ptr | inherits |
| [subscriptions.SubscriptionChangedLogEntry](subscriptions.md#subscriptionchangedlogentry) | logentry_ptr | inherits |
| [subscriptions.SubscriptionPriceChangedLogEntry](subscriptions.md#subscriptionpricechangedlogentry) | logentry_ptr | inherits |
| [subscriptions.SubscriptionTrialChangedLogEntry](subscriptions.md#subscriptiontrialchangedlogentry) | logentry_ptr | inherits |
| [subscriptions.SubscriptionsRevokedLogEntry](subscriptions.md#subscriptionsrevokedlogentry) | logentry_ptr | inherits |
| [utils.CoopSharesImportUpdatedLogEntry](utils.md#coopsharesimportupdatedlogentry) | logentry_ptr | inherits |
| [utils.CoopSharesImportedLogEntry](utils.md#coopsharesimportedlogentry) | logentry_ptr | inherits |
| [utils.MemberImportUpdatedLogEntry](utils.md#memberimportupdatedlogentry) | logentry_ptr | inherits |
| [utils.MemberImportedLogEntry](utils.md#memberimportedlogentry) | logentry_ptr | inherits |
| [utils.SubscriptionImportUpdatedLogEntry](utils.md#subscriptionimportupdatedlogentry) | logentry_ptr | inherits |
| [utils.SubscriptionImportedLogEntry](utils.md#subscriptionimportedlogentry) | logentry_ptr | inherits |
| [waiting_list.WaitingListChangeConfirmedLogEntry](waiting_list.md#waitinglistchangeconfirmedlogentry) | logentry_ptr | inherits |
| [wirgarten.EditFuturePaymentLogEntry](wirgarten.md#editfuturepaymentlogentry) | logentry_ptr | inherits |
| [wirgarten.MemberExtraEmailConfirmedLogEntry](wirgarten.md#memberextraemailconfirmedlogentry) | logentry_ptr | inherits |
| [wirgarten.MemberExtraEmailCreatedLogEntry](wirgarten.md#memberextraemailcreatedlogentry) | logentry_ptr | inherits |
| [wirgarten.MemberExtraEmailDeletedLogEntry](wirgarten.md#memberextraemaildeletedlogentry) | logentry_ptr | inherits |
| [wirgarten.MemberExtraEmailSubscriptionsChangedLogEntry](wirgarten.md#memberextraemailsubscriptionschangedlogentry) | logentry_ptr | inherits |
| [wirgarten.MemberExtraEmailUpdatedLogEntry](wirgarten.md#memberextraemailupdatedlogentry) | logentry_ptr | inherits |
| [wirgarten.MemberUnsubscribedFromMailingListsLogEntry](wirgarten.md#memberunsubscribedfrommailinglistslogentry) | logentry_ptr | inherits |
| [wirgarten.SubscriptionChangeLogEntry](wirgarten.md#subscriptionchangelogentry) | logentry_ptr | inherits |
| [wirgarten.TransferCoopSharesLogEntry](wirgarten.md#transfercoopshareslogentry) | logentry_ptr | inherits |

### TextLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [LogEntry](#logentry) | inherits |

Not referenced by other models.
