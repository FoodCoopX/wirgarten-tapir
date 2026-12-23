# Data model

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

## References between apps

Each arrow counts the relations from the models of one app to the models of another, by on_delete behaviour. `inherits` is multi-table inheritance.

```mermaid
flowchart LR
    accounts
    associations
    bakery
    bestell_wizard
    bidding_round
    configuration
    coop
    core
    deliveries
    generic_exports
    invoice
    log
    payments
    pickup_locations
    solidarity_contribution
    subscriptions
    tapir_mail
    utils
    waiting_list
    wirgarten
    accounts -->|"inherits 1"| log
    associations -->|"inherits 4"| log
    associations -->|"CASCADE 2"| wirgarten
    bakery -->|"CASCADE 5"| wirgarten
    bestell_wizard -->|"CASCADE 1"| wirgarten
    bidding_round -->|"inherits 1"| log
    bidding_round -->|"CASCADE 1, SET_NULL 1"| solidarity_contribution
    bidding_round -->|"CASCADE 7"| wirgarten
    coop -->|"inherits 4"| log
    deliveries -->|"inherits 4"| log
    deliveries -->|"CASCADE 5"| wirgarten
    generic_exports -->|"CASCADE 2"| wirgarten
    invoice -->|"inherits 3"| log
    invoice -->|"SET_NULL 1"| payments
    invoice -->|"PROTECT 1, SET_NULL 4"| wirgarten
    log -->|"CASCADE 1, PROTECT 1"| accounts
    payments -->|"PROTECT 1"| deliveries
    payments -->|"inherits 6"| log
    payments -->|"CASCADE 3, PROTECT 1, SET_NULL 1"| wirgarten
    pickup_locations -->|"inherits 2"| log
    pickup_locations -->|"CASCADE 3"| wirgarten
    solidarity_contribution -->|"inherits 1"| log
    solidarity_contribution -->|"CASCADE 1"| wirgarten
    subscriptions -->|"inherits 4"| log
    subscriptions -->|"CASCADE 2, SET_NULL 2"| wirgarten
    tapir_mail -->|"CASCADE 2"| wirgarten
    utils -->|"inherits 6"| log
    waiting_list -->|"inherits 1"| log
    wirgarten -->|"inherits 1"| accounts
    wirgarten -->|"SET_NULL 1"| associations
    wirgarten -->|"CASCADE 1"| bidding_round
    wirgarten -->|"inherits 9"| log
    click accounts href "accounts/"
    click associations href "associations/"
    click bakery href "bakery/"
    click bestell_wizard href "bestell_wizard/"
    click bidding_round href "bidding_round/"
    click configuration href "configuration/"
    click coop href "coop/"
    click core href "core/"
    click deliveries href "deliveries/"
    click generic_exports href "generic_exports/"
    click invoice href "invoice/"
    click log href "log/"
    click payments href "payments/"
    click pickup_locations href "pickup_locations/"
    click solidarity_contribution href "solidarity_contribution/"
    click subscriptions href "subscriptions/"
    click tapir_mail href "tapir_mail/"
    click utils href "utils/"
    click waiting_list href "waiting_list/"
    click wirgarten href "wirgarten/"
```

## Entity relationships across apps

Only the models and relations that cross an app boundary.

```mermaid
erDiagram
    LogEntry ||--o| UpdateTapirUserLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| AssociationDepositAgreedLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ AssociationDepositTransaction : "member CASCADE"
    Member ||--o{ AssociationMembership : "member CASCADE"
    LogEntry ||--o| AssociationMembershipCreatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| AssociationMembershipDeletedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| AssociationMembershipUpdatedLogEntry : "logentry_ptr CASCADE"
    PickupLocation ||--o{ BreadCapacityPickupLocation : "pickup_location CASCADE"
    Subscription ||--o{ BreadDelivery : "subscription CASCADE"
    PickupLocation ||--o{ BreadsPerPickupLocationPerWeek : "pickup_location CASCADE"
    PickupLocation ||--o{ PreferenceSatisfactionLogging : "pickup_location CASCADE"
    Member ||--o| PreferredBread : "member CASCADE"
    ProductType ||--o{ ProductTypeAccordionInBestellWizard : "product_type CASCADE"
    Member ||--o{ Bid : "member CASCADE"
    Product ||--o{ Bid : "product CASCADE"
    GrowingPeriod ||--o{ BiddingRound : "growing_period CASCADE"
    ProductType ||--o{ BiddingRound : "product_type CASCADE"
    Subscription ||--o{ BiddingRoundCreatedSubscription : "subscription CASCADE"
    LogEntry ||--o| BiddingRoundMemberResetLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ BiddingRoundMemberSoliChange : "member CASCADE"
    SolidarityContribution |o--o{ BiddingRoundMemberSoliChange : "previous_contribution SET_NULL"
    SolidarityContribution ||--o{ BiddingRoundMemberSoliChange : "created_contribution CASCADE"
    Product ||--o{ BiddingRoundProductPrice : "product CASCADE"
    LogEntry ||--o| CoopSharesCancelledDuringTrialLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| CoopSharesCancelledLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| CoopSharesPurchasedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| CoopSharesRevokedLogEntry : "logentry_ptr CASCADE"
    ProductType ||--o{ CustomCycleScheduledDeliveryWeek : "product_type CASCADE"
    GrowingPeriod ||--o{ CustomCycleScheduledDeliveryWeek : "growing_period CASCADE"
    GrowingPeriod ||--o{ DeliveryDayAdjustment : "growing_period CASCADE"
    Member ||--o{ DeliveryDonation : "member CASCADE"
    LogEntry ||--o| DeliveryDonationCancelledLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| DeliveryDonationUsedLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ Joker : "member CASCADE"
    LogEntry ||--o| JokerCancelledLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| JokerUsedLogEntry : "logentry_ptr CASCADE"
    ExportedFile ||--o{ AutomatedCsvExportResult : "file CASCADE"
    ExportedFile ||--o{ AutomatedPdfExportResult : "file CASCADE"
    Member ||--o{ Invoice : "member PROTECT"
    GrowingPeriod |o--o{ Invoice : "growing_period SET_NULL"
    ExportedFile |o--o{ Invoice : "pdf_file SET_NULL"
    ExportedFile |o--o{ Invoice : "zugferd_file SET_NULL"
    LogEntry ||--o| InvoiceCancelledLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| InvoiceCreatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| InvoiceDeletedLogEntry : "logentry_ptr CASCADE"
    Payment |o--o{ InvoiceItem : "payment SET_NULL"
    MemberCredit |o--o{ InvoiceItem : "member_credit SET_NULL"
    TapirUser |o--o{ LogEntry : "actor CASCADE"
    TapirUser |o--o{ LogEntry : "user PROTECT"
    Member ||--o{ MemberCredit : "member CASCADE"
    PickupLocation |o--o{ MemberCredit : "pickup_location PROTECT"
    Joker |o--o| MemberCredit : "joker PROTECT"
    Payment |o--o| MemberCredit : "payout_payment SET_NULL"
    LogEntry ||--o| MemberCreditCreatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberCreditSettledLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ MemberPaymentRhythm : "member CASCADE"
    LogEntry ||--o| MemberPaymentRhythmChangeLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ PaymentExportExclusionPeriod : "member CASCADE"
    LogEntry ||--o| PaymentExportExclusionPeriodCreatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| PaymentExportExclusionPeriodDeletedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| PaymentExportExclusionPeriodUpdatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberDeliveryAddressChangedLogEntry : "logentry_ptr CASCADE"
    PickupLocation ||--o{ PickupLocationBasketCapacity : "pickup_location CASCADE"
    LogEntry ||--o| PickupLocationChangedLogEntry : "logentry_ptr CASCADE"
    PickupLocation ||--o{ PickupLocationDeliveryCharge : "pickup_location CASCADE"
    Product ||--o{ ProductBasketSizeEquivalence : "product CASCADE"
    Member ||--o{ SolidarityContribution : "member CASCADE"
    LogEntry ||--o| SolidarityContributionChangedLogEntry : "logentry_ptr CASCADE"
    ProductType ||--o{ NoticePeriod : "product_type CASCADE"
    GrowingPeriod ||--o{ NoticePeriod : "growing_period CASCADE"
    LogEntry ||--o| SubscriptionChangedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| SubscriptionPriceChangedLogEntry : "logentry_ptr CASCADE"
    Subscription |o--o{ SubscriptionPriceChangedLogEntry : "subscription SET_NULL"
    LogEntry ||--o| SubscriptionTrialChangedLogEntry : "logentry_ptr CASCADE"
    Subscription |o--o{ SubscriptionTrialChangedLogEntry : "subscription SET_NULL"
    LogEntry ||--o| SubscriptionsRevokedLogEntry : "logentry_ptr CASCADE"
    Member |o--o{ InternalRecipientCategoryRegistration : "member CASCADE"
    MemberExtraEmail |o--o{ InternalRecipientCategoryRegistration : "member_extra_email CASCADE"
    LogEntry ||--o| CoopSharesImportUpdatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| CoopSharesImportedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberImportUpdatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberImportedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| SubscriptionImportUpdatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| SubscriptionImportedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| WaitingListChangeConfirmedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| EditFuturePaymentLogEntry : "logentry_ptr CASCADE"
    TapirUser ||--o| Member : "tapiruser_ptr CASCADE"
    LogEntry ||--o| MemberExtraEmailConfirmedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberExtraEmailCreatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberExtraEmailDeletedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberExtraEmailSubscriptionsChangedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberExtraEmailUpdatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberUnsubscribedFromMailingListsLogEntry : "logentry_ptr CASCADE"
    BiddingRound |o--o{ OrderFeedback : "bidding_round CASCADE"
    AssociationDepositTransaction |o--o{ Payment : "association_deposit_transaction SET_NULL"
    LogEntry ||--o| SubscriptionChangeLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| TransferCoopSharesLogEntry : "logentry_ptr CASCADE"
```

## Classes across apps

The same models as UML classes, grouped by app. Methods are triggers, see below.

```mermaid
classDiagram
    namespace accounts {
        class TapirUser
        class UpdateTapirUserLogEntry
    }
    namespace associations {
        class AssociationDepositAgreedLogEntry
        class AssociationDepositTransaction
        class AssociationMembership
        class AssociationMembershipCreatedLogEntry
        class AssociationMembershipDeletedLogEntry
        class AssociationMembershipUpdatedLogEntry
    }
    namespace bakery {
        class BreadCapacityPickupLocation
        class BreadDelivery
        class BreadsPerPickupLocationPerWeek
        class PreferenceSatisfactionLogging
        class PreferredBread
    }
    namespace bestell_wizard {
        class ProductTypeAccordionInBestellWizard
    }
    namespace bidding_round {
        class Bid
        class BiddingRound
        class BiddingRoundCreatedSubscription
        class BiddingRoundMemberResetLogEntry
        class BiddingRoundMemberSoliChange
        class BiddingRoundProductPrice
    }
    namespace coop {
        class CoopSharesCancelledDuringTrialLogEntry
        class CoopSharesCancelledLogEntry
        class CoopSharesPurchasedLogEntry
        class CoopSharesRevokedLogEntry
    }
    namespace deliveries {
        class CustomCycleScheduledDeliveryWeek
        class DeliveryDayAdjustment
        class DeliveryDonation
        class DeliveryDonationCancelledLogEntry
        class DeliveryDonationUsedLogEntry
        class Joker
        class JokerCancelledLogEntry
        class JokerUsedLogEntry
    }
    namespace generic_exports {
        class AutomatedCsvExportResult
        class AutomatedPdfExportResult
    }
    namespace invoice {
        class Invoice
        class InvoiceCancelledLogEntry
        class InvoiceCreatedLogEntry
        class InvoiceDeletedLogEntry
        class InvoiceItem
    }
    namespace log {
        class LogEntry {
            +save()
        }
    }
    namespace payments {
        class MemberCredit
        class MemberCreditCreatedLogEntry
        class MemberCreditSettledLogEntry
        class MemberPaymentRhythm
        class MemberPaymentRhythmChangeLogEntry
        class PaymentExportExclusionPeriod
        class PaymentExportExclusionPeriodCreatedLogEntry
        class PaymentExportExclusionPeriodDeletedLogEntry
        class PaymentExportExclusionPeriodUpdatedLogEntry
    }
    namespace pickup_locations {
        class MemberDeliveryAddressChangedLogEntry
        class PickupLocationBasketCapacity
        class PickupLocationChangedLogEntry
        class PickupLocationDeliveryCharge
        class ProductBasketSizeEquivalence
    }
    namespace solidarity_contribution {
        class SolidarityContribution
        class SolidarityContributionChangedLogEntry
    }
    namespace subscriptions {
        class NoticePeriod
        class SubscriptionChangedLogEntry
        class SubscriptionPriceChangedLogEntry
        class SubscriptionTrialChangedLogEntry
        class SubscriptionsRevokedLogEntry
    }
    namespace tapir_mail {
        class InternalRecipientCategoryRegistration
    }
    namespace utils {
        class CoopSharesImportUpdatedLogEntry
        class CoopSharesImportedLogEntry
        class MemberImportUpdatedLogEntry
        class MemberImportedLogEntry
        class SubscriptionImportUpdatedLogEntry
        class SubscriptionImportedLogEntry
    }
    namespace waiting_list {
        class WaitingListChangeConfirmedLogEntry
    }
    namespace wirgarten {
        class EditFuturePaymentLogEntry
        class ExportedFile
        class GrowingPeriod
        class Member
        class MemberExtraEmail
        class MemberExtraEmailConfirmedLogEntry
        class MemberExtraEmailCreatedLogEntry
        class MemberExtraEmailDeletedLogEntry
        class MemberExtraEmailSubscriptionsChangedLogEntry
        class MemberExtraEmailUpdatedLogEntry
        class MemberUnsubscribedFromMailingListsLogEntry
        class OrderFeedback
        class Payment
        class PickupLocation
        class Product
        class ProductType
        class Subscription
        class SubscriptionChangeLogEntry
        class TransferCoopSharesLogEntry
    }
    LogEntry <|-- UpdateTapirUserLogEntry
    LogEntry <|-- AssociationDepositAgreedLogEntry
    AssociationDepositTransaction "*" --> "1" Member : member CASCADE
    AssociationMembership "*" --> "1" Member : member CASCADE
    LogEntry <|-- AssociationMembershipCreatedLogEntry
    LogEntry <|-- AssociationMembershipDeletedLogEntry
    LogEntry <|-- AssociationMembershipUpdatedLogEntry
    BreadCapacityPickupLocation "*" --> "1" PickupLocation : pickup_location CASCADE
    BreadDelivery "*" --> "1" Subscription : subscription CASCADE
    BreadsPerPickupLocationPerWeek "*" --> "1" PickupLocation : pickup_location CASCADE
    PreferenceSatisfactionLogging "*" --> "1" PickupLocation : pickup_location CASCADE
    PreferredBread "0..1" --> "1" Member : member CASCADE
    ProductTypeAccordionInBestellWizard "*" --> "1" ProductType : product_type CASCADE
    Bid "*" --> "1" Member : member CASCADE
    Bid "*" --> "1" Product : product CASCADE
    BiddingRound "*" --> "1" GrowingPeriod : growing_period CASCADE
    BiddingRound "*" --> "1" ProductType : product_type CASCADE
    BiddingRoundCreatedSubscription "*" --> "1" Subscription : subscription CASCADE
    LogEntry <|-- BiddingRoundMemberResetLogEntry
    BiddingRoundMemberSoliChange "*" --> "1" Member : member CASCADE
    BiddingRoundMemberSoliChange "*" --> "0..1" SolidarityContribution : previous_contribution SET_NULL
    BiddingRoundMemberSoliChange "*" --> "1" SolidarityContribution : created_contribution CASCADE
    BiddingRoundProductPrice "*" --> "1" Product : product CASCADE
    LogEntry <|-- CoopSharesCancelledDuringTrialLogEntry
    LogEntry <|-- CoopSharesCancelledLogEntry
    LogEntry <|-- CoopSharesPurchasedLogEntry
    LogEntry <|-- CoopSharesRevokedLogEntry
    CustomCycleScheduledDeliveryWeek "*" --> "1" ProductType : product_type CASCADE
    CustomCycleScheduledDeliveryWeek "*" --> "1" GrowingPeriod : growing_period CASCADE
    DeliveryDayAdjustment "*" --> "1" GrowingPeriod : growing_period CASCADE
    DeliveryDonation "*" --> "1" Member : member CASCADE
    LogEntry <|-- DeliveryDonationCancelledLogEntry
    LogEntry <|-- DeliveryDonationUsedLogEntry
    Joker "*" --> "1" Member : member CASCADE
    LogEntry <|-- JokerCancelledLogEntry
    LogEntry <|-- JokerUsedLogEntry
    AutomatedCsvExportResult "*" --> "1" ExportedFile : file CASCADE
    AutomatedPdfExportResult "*" --> "1" ExportedFile : file CASCADE
    Invoice "*" --> "1" Member : member PROTECT
    Invoice "*" --> "0..1" GrowingPeriod : growing_period SET_NULL
    Invoice "*" --> "0..1" ExportedFile : pdf_file SET_NULL
    Invoice "*" --> "0..1" ExportedFile : zugferd_file SET_NULL
    LogEntry <|-- InvoiceCancelledLogEntry
    LogEntry <|-- InvoiceCreatedLogEntry
    LogEntry <|-- InvoiceDeletedLogEntry
    InvoiceItem "*" --> "0..1" Payment : payment SET_NULL
    InvoiceItem "*" --> "0..1" MemberCredit : member_credit SET_NULL
    LogEntry "*" --> "0..1" TapirUser : actor CASCADE
    LogEntry "*" --> "0..1" TapirUser : user PROTECT
    MemberCredit "*" --> "1" Member : member CASCADE
    MemberCredit "*" --> "0..1" PickupLocation : pickup_location PROTECT
    MemberCredit "0..1" --> "0..1" Joker : joker PROTECT
    MemberCredit "0..1" --> "0..1" Payment : payout_payment SET_NULL
    LogEntry <|-- MemberCreditCreatedLogEntry
    LogEntry <|-- MemberCreditSettledLogEntry
    MemberPaymentRhythm "*" --> "1" Member : member CASCADE
    LogEntry <|-- MemberPaymentRhythmChangeLogEntry
    PaymentExportExclusionPeriod "*" --> "1" Member : member CASCADE
    LogEntry <|-- PaymentExportExclusionPeriodCreatedLogEntry
    LogEntry <|-- PaymentExportExclusionPeriodDeletedLogEntry
    LogEntry <|-- PaymentExportExclusionPeriodUpdatedLogEntry
    LogEntry <|-- MemberDeliveryAddressChangedLogEntry
    PickupLocationBasketCapacity "*" --> "1" PickupLocation : pickup_location CASCADE
    LogEntry <|-- PickupLocationChangedLogEntry
    PickupLocationDeliveryCharge "*" --> "1" PickupLocation : pickup_location CASCADE
    ProductBasketSizeEquivalence "*" --> "1" Product : product CASCADE
    SolidarityContribution "*" --> "1" Member : member CASCADE
    LogEntry <|-- SolidarityContributionChangedLogEntry
    NoticePeriod "*" --> "1" ProductType : product_type CASCADE
    NoticePeriod "*" --> "1" GrowingPeriod : growing_period CASCADE
    LogEntry <|-- SubscriptionChangedLogEntry
    LogEntry <|-- SubscriptionPriceChangedLogEntry
    SubscriptionPriceChangedLogEntry "*" --> "0..1" Subscription : subscription SET_NULL
    LogEntry <|-- SubscriptionTrialChangedLogEntry
    SubscriptionTrialChangedLogEntry "*" --> "0..1" Subscription : subscription SET_NULL
    LogEntry <|-- SubscriptionsRevokedLogEntry
    InternalRecipientCategoryRegistration "*" --> "0..1" Member : member CASCADE
    InternalRecipientCategoryRegistration "*" --> "0..1" MemberExtraEmail : member_extra_email CASCADE
    LogEntry <|-- CoopSharesImportUpdatedLogEntry
    LogEntry <|-- CoopSharesImportedLogEntry
    LogEntry <|-- MemberImportUpdatedLogEntry
    LogEntry <|-- MemberImportedLogEntry
    LogEntry <|-- SubscriptionImportUpdatedLogEntry
    LogEntry <|-- SubscriptionImportedLogEntry
    LogEntry <|-- WaitingListChangeConfirmedLogEntry
    LogEntry <|-- EditFuturePaymentLogEntry
    TapirUser <|-- Member
    LogEntry <|-- MemberExtraEmailConfirmedLogEntry
    LogEntry <|-- MemberExtraEmailCreatedLogEntry
    LogEntry <|-- MemberExtraEmailDeletedLogEntry
    LogEntry <|-- MemberExtraEmailSubscriptionsChangedLogEntry
    LogEntry <|-- MemberExtraEmailUpdatedLogEntry
    LogEntry <|-- MemberUnsubscribedFromMailingListsLogEntry
    OrderFeedback "*" --> "0..1" BiddingRound : bidding_round CASCADE
    Payment "*" --> "0..1" AssociationDepositTransaction : association_deposit_transaction SET_NULL
    LogEntry <|-- SubscriptionChangeLogEntry
    LogEntry <|-- TransferCoopSharesLogEntry
    click AssociationDepositAgreedLogEntry href "associations/#associationdepositagreedlogentry"
    click AssociationDepositTransaction href "associations/#associationdeposittransaction"
    click AssociationMembership href "associations/#associationmembership"
    click AssociationMembershipCreatedLogEntry href "associations/#associationmembershipcreatedlogentry"
    click AssociationMembershipDeletedLogEntry href "associations/#associationmembershipdeletedlogentry"
    click AssociationMembershipUpdatedLogEntry href "associations/#associationmembershipupdatedlogentry"
    click AutomatedCsvExportResult href "generic_exports/#automatedcsvexportresult"
    click AutomatedPdfExportResult href "generic_exports/#automatedpdfexportresult"
    click Bid href "bidding_round/#bid"
    click BiddingRound href "bidding_round/#biddinground"
    click BiddingRoundCreatedSubscription href "bidding_round/#biddingroundcreatedsubscription"
    click BiddingRoundMemberResetLogEntry href "bidding_round/#biddingroundmemberresetlogentry"
    click BiddingRoundMemberSoliChange href "bidding_round/#biddingroundmembersolichange"
    click BiddingRoundProductPrice href "bidding_round/#biddingroundproductprice"
    click BreadCapacityPickupLocation href "bakery/#breadcapacitypickuplocation"
    click BreadDelivery href "bakery/#breaddelivery"
    click BreadsPerPickupLocationPerWeek href "bakery/#breadsperpickuplocationperweek"
    click CoopSharesCancelledDuringTrialLogEntry href "coop/#coopsharescancelledduringtriallogentry"
    click CoopSharesCancelledLogEntry href "coop/#coopsharescancelledlogentry"
    click CoopSharesImportUpdatedLogEntry href "utils/#coopsharesimportupdatedlogentry"
    click CoopSharesImportedLogEntry href "utils/#coopsharesimportedlogentry"
    click CoopSharesPurchasedLogEntry href "coop/#coopsharespurchasedlogentry"
    click CoopSharesRevokedLogEntry href "coop/#coopsharesrevokedlogentry"
    click CustomCycleScheduledDeliveryWeek href "deliveries/#customcyclescheduleddeliveryweek"
    click DeliveryDayAdjustment href "deliveries/#deliverydayadjustment"
    click DeliveryDonation href "deliveries/#deliverydonation"
    click DeliveryDonationCancelledLogEntry href "deliveries/#deliverydonationcancelledlogentry"
    click DeliveryDonationUsedLogEntry href "deliveries/#deliverydonationusedlogentry"
    click EditFuturePaymentLogEntry href "wirgarten/#editfuturepaymentlogentry"
    click ExportedFile href "wirgarten/#exportedfile"
    click GrowingPeriod href "wirgarten/#growingperiod"
    click InternalRecipientCategoryRegistration href "tapir_mail/#internalrecipientcategoryregistration"
    click Invoice href "invoice/#invoice"
    click InvoiceCancelledLogEntry href "invoice/#invoicecancelledlogentry"
    click InvoiceCreatedLogEntry href "invoice/#invoicecreatedlogentry"
    click InvoiceDeletedLogEntry href "invoice/#invoicedeletedlogentry"
    click InvoiceItem href "invoice/#invoiceitem"
    click Joker href "deliveries/#joker"
    click JokerCancelledLogEntry href "deliveries/#jokercancelledlogentry"
    click JokerUsedLogEntry href "deliveries/#jokerusedlogentry"
    click LogEntry href "log/#logentry"
    click Member href "wirgarten/#member"
    click MemberCredit href "payments/#membercredit"
    click MemberCreditCreatedLogEntry href "payments/#membercreditcreatedlogentry"
    click MemberCreditSettledLogEntry href "payments/#membercreditsettledlogentry"
    click MemberDeliveryAddressChangedLogEntry href "pickup_locations/#memberdeliveryaddresschangedlogentry"
    click MemberExtraEmail href "wirgarten/#memberextraemail"
    click MemberExtraEmailConfirmedLogEntry href "wirgarten/#memberextraemailconfirmedlogentry"
    click MemberExtraEmailCreatedLogEntry href "wirgarten/#memberextraemailcreatedlogentry"
    click MemberExtraEmailDeletedLogEntry href "wirgarten/#memberextraemaildeletedlogentry"
    click MemberExtraEmailSubscriptionsChangedLogEntry href "wirgarten/#memberextraemailsubscriptionschangedlogentry"
    click MemberExtraEmailUpdatedLogEntry href "wirgarten/#memberextraemailupdatedlogentry"
    click MemberImportUpdatedLogEntry href "utils/#memberimportupdatedlogentry"
    click MemberImportedLogEntry href "utils/#memberimportedlogentry"
    click MemberPaymentRhythm href "payments/#memberpaymentrhythm"
    click MemberPaymentRhythmChangeLogEntry href "payments/#memberpaymentrhythmchangelogentry"
    click MemberUnsubscribedFromMailingListsLogEntry href "wirgarten/#memberunsubscribedfrommailinglistslogentry"
    click NoticePeriod href "subscriptions/#noticeperiod"
    click OrderFeedback href "wirgarten/#orderfeedback"
    click Payment href "wirgarten/#payment"
    click PaymentExportExclusionPeriod href "payments/#paymentexportexclusionperiod"
    click PaymentExportExclusionPeriodCreatedLogEntry href "payments/#paymentexportexclusionperiodcreatedlogentry"
    click PaymentExportExclusionPeriodDeletedLogEntry href "payments/#paymentexportexclusionperioddeletedlogentry"
    click PaymentExportExclusionPeriodUpdatedLogEntry href "payments/#paymentexportexclusionperiodupdatedlogentry"
    click PickupLocation href "wirgarten/#pickuplocation"
    click PickupLocationBasketCapacity href "pickup_locations/#pickuplocationbasketcapacity"
    click PickupLocationChangedLogEntry href "pickup_locations/#pickuplocationchangedlogentry"
    click PickupLocationDeliveryCharge href "pickup_locations/#pickuplocationdeliverycharge"
    click PreferenceSatisfactionLogging href "bakery/#preferencesatisfactionlogging"
    click PreferredBread href "bakery/#preferredbread"
    click Product href "wirgarten/#product"
    click ProductBasketSizeEquivalence href "pickup_locations/#productbasketsizeequivalence"
    click ProductType href "wirgarten/#producttype"
    click ProductTypeAccordionInBestellWizard href "bestell_wizard/#producttypeaccordioninbestellwizard"
    click SolidarityContribution href "solidarity_contribution/#solidaritycontribution"
    click SolidarityContributionChangedLogEntry href "solidarity_contribution/#solidaritycontributionchangedlogentry"
    click Subscription href "wirgarten/#subscription"
    click SubscriptionChangeLogEntry href "wirgarten/#subscriptionchangelogentry"
    click SubscriptionChangedLogEntry href "subscriptions/#subscriptionchangedlogentry"
    click SubscriptionImportUpdatedLogEntry href "utils/#subscriptionimportupdatedlogentry"
    click SubscriptionImportedLogEntry href "utils/#subscriptionimportedlogentry"
    click SubscriptionPriceChangedLogEntry href "subscriptions/#subscriptionpricechangedlogentry"
    click SubscriptionTrialChangedLogEntry href "subscriptions/#subscriptiontrialchangedlogentry"
    click SubscriptionsRevokedLogEntry href "subscriptions/#subscriptionsrevokedlogentry"
    click TapirUser href "accounts/#tapiruser"
    click TransferCoopSharesLogEntry href "wirgarten/#transfercoopshareslogentry"
    click UpdateTapirUserLogEntry href "accounts/#updatetapiruserlogentry"
    click WaitingListChangeConfirmedLogEntry href "waiting_list/#waitinglistchangeconfirmedlogentry"
```

## Triggers

Code that runs when an object is saved or deleted: signal receivers and overridden `save()`/`delete()` methods. Subclasses inherit overridden methods.

| App | Model | Trigger | Handler |
|---|---|---|---|
| log | LogEntry | save | `tapir.log.models.LogEntry.save` |
| wirgarten | WaitingListEntry | post_save | `tapir.wirgarten.tapirmail.create_or_update_recipient` |
| wirgarten | WaitingListEntry | post_delete | `tapir.wirgarten.tapirmail.delete_recipient` |

Timestamps that Django sets automatically:

- `auto_now`: updated_at (84 models)
- `auto_now_add`: created_at (85 models), created_date (1 model), timestamp (2 models)

## Pages per app

All fields of each model; relations to models of other apps are drawn too.

- [accounts](accounts.md): EmailChangeRequest, TapirUser, UpdateTapirUserLogEntry
- [associations](associations.md): AssociationDepositAgreedLogEntry, AssociationDepositTransaction, AssociationMembership, AssociationMembershipCreatedLogEntry, AssociationMembershipDeletedLogEntry, AssociationMembershipType, AssociationMembershipTypePrice, AssociationMembershipUpdatedLogEntry
- [bakery](bakery.md): AvailableBreadsForDeliveryDay, Bread, BreadCapacityPickupLocation, BreadContent, BreadDelivery, BreadGroup, BreadLabel, BreadSpecificsPerDeliveryDay, BreadsPerPickupLocationPerWeek, BreadsToBakePerWeek, Ingredient, PreferenceSatisfactionLogging, PreferredBread, StoveSession
- [bestell_wizard](bestell_wizard.md): ProductTypeAccordionInBestellWizard
- [bidding_round](bidding_round.md): Bid, BiddingRound, BiddingRoundCreatedSubscription, BiddingRoundMemberResetLogEntry, BiddingRoundMemberSoliChange, BiddingRoundProductPrice
- [configuration](configuration.md): TapirParameter
- [coop](coop.md): CoopSharesCancelledDuringTrialLogEntry, CoopSharesCancelledLogEntry, CoopSharesPurchasedLogEntry, CoopSharesRevokedLogEntry
- [core](core.md): DatabaseWriteTest, MailingListTemplate
- [deliveries](deliveries.md): CustomCycleScheduledDeliveryWeek, DeliveryDayAdjustment, DeliveryDonation, DeliveryDonationCancelledLogEntry, DeliveryDonationUsedLogEntry, Joker, JokerCancelledLogEntry, JokerUsedLogEntry
- [generic_exports](generic_exports.md): AutomatedCsvExportResult, AutomatedPdfExportResult, CsvExport, PdfExport
- [invoice](invoice.md): Invoice, InvoiceCancelledLogEntry, InvoiceCreatedLogEntry, InvoiceDeletedLogEntry, InvoiceItem, InvoiceNumberSequence
- [log](log.md): EmailLogEntry, LogEntry, TextLogEntry
- [payments](payments.md): MemberCredit, MemberCreditCreatedLogEntry, MemberCreditSettledLogEntry, MemberPaymentRhythm, MemberPaymentRhythmChangeLogEntry, PaymentExportExclusionPeriod, PaymentExportExclusionPeriodCreatedLogEntry, PaymentExportExclusionPeriodDeletedLogEntry, PaymentExportExclusionPeriodUpdatedLogEntry
- [pickup_locations](pickup_locations.md): MemberDeliveryAddressChangedLogEntry, PickupLocationBasketCapacity, PickupLocationChangedLogEntry, PickupLocationDeliveryCharge, ProductBasketSizeEquivalence
- [solidarity_contribution](solidarity_contribution.md): SolidarityContribution, SolidarityContributionChangedLogEntry
- [subscriptions](subscriptions.md): NoticePeriod, SubscriptionChangedLogEntry, SubscriptionPriceChangedLogEntry, SubscriptionTrialChangedLogEntry, SubscriptionsRevokedLogEntry
- [tapir_mail](tapir_mail.md): EmailConfiguration, EmailConfigurationDispatch, EmailConfigurationVersion, EmailDispatch, EmailTemplate, ExternalRecipient, ExternalRecipientConfirmation, InternalRecipientCategoryRegistration, MailCategory, StaticSegment, StaticSegmentRecipient
- [utils](utils.md): CoopSharesImportUpdatedLogEntry, CoopSharesImportedLogEntry, MemberImportUpdatedLogEntry, MemberImportedLogEntry, SubscriptionImportUpdatedLogEntry, SubscriptionImportedLogEntry
- [waiting_list](waiting_list.md): WaitingListChangeConfirmedLogEntry
- [wirgarten](wirgarten.md): CoopShareTransaction, Deliveries, DeliveryExceptionPeriod, EditFuturePaymentLogEntry, ExportedFile, GrowingPeriod, LocationRoute, MandateReference, Member, MemberExtraEmail, MemberExtraEmailConfirmedLogEntry, MemberExtraEmailCreatedLogEntry, MemberExtraEmailDeletedLogEntry, MemberExtraEmailSubscriptionsChangedLogEntry, MemberExtraEmailUpdatedLogEntry, MemberPickupLocation, MemberUnsubscribedFromMailingListsLogEntry, OrderFeedback, Payment, PaymentTransaction, PickupLocation, PickupLocationCapability, PickupLocationOpeningTime, Product, ProductCapacity, ProductPrice, ProductType, QuestionaireCancellationReasonResponse, QuestionaireTrafficSourceOption, QuestionaireTrafficSourceResponse, ReceivedCoopSharesLogEntry, ScheduledTask, Subscription, SubscriptionChangeLogEntry, TaxRate, TransferCoopSharesLogEntry, WaitingListEntry, WaitingListPickupLocationWish, WaitingListProductWish
