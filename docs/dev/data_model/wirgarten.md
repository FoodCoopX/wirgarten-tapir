# wirgarten

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

## Entity relationship diagram

```mermaid
erDiagram
    CoopShareTransaction {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        DateTimeField admin_confirmed
        DateTimeField auto_confirmed
        CharField transaction_type
        ForeignKey member FK
        SmallIntegerField quantity
        DecimalField share_price
        DateTimeField timestamp
        DateField valid_at
        ForeignKey mandate_ref FK
        ForeignKey transfer_member FK
    }
    Deliveries {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        DateField delivery_date
        ForeignKey pickup_location FK
    }
    DeliveryExceptionPeriod {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        DateField start_date
        DateField end_date
        ForeignKey product_type FK
        CharField comment
    }
    EditFuturePaymentLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField old_values
        HStoreField new_values
        CharField comment
    }
    ExportedFile {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField name
        CharField type
        BinaryField file
    }
    GrowingPeriod {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        DateField start_date
        DateField end_date
        ArrayField weeks_without_delivery
        IntegerField max_jokers_per_member
        CharField joker_restrictions
        BooleanField is_available_in_bestell_wizard
    }
    LocationRoute {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        TextField name UK
    }
    MandateReference {
        CharField ref PK
        ForeignKey member FK
        DateTimeField start_ts
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
    }
    Member {
        OneToOneField tapiruser_ptr PK
        CharField account_owner
        CharField iban
        DateTimeField sepa_consent
        DateTimeField withdrawal_consent
        DateTimeField privacy_consent
        DateTimeField created_at "auto_now_add"
        IntegerField member_no UK
        BooleanField is_student
        CharField pseudonym
        BooleanField has_received_membership_started_mail
        BooleanField delivery_same_as_billing_address
        CharField delivery_street
        CharField delivery_street_2
        CharField delivery_postcode
        CharField delivery_city
        CharField delivery_country
        CharField delivery_drop_off_location
    }
    MemberExtraEmail {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        CharField email
        CharField first_name
        CharField last_name
        DateTimeField confirmed_on
        BooleanField receives_direct_mails
    }
    MemberExtraEmailConfirmedLogEntry {
        OneToOneField logentry_ptr PK
        CharField email
    }
    MemberExtraEmailCreatedLogEntry {
        OneToOneField logentry_ptr PK
        CharField email
        CharField first_name
        CharField last_name
    }
    MemberExtraEmailDeletedLogEntry {
        OneToOneField logentry_ptr PK
        CharField email
    }
    MemberExtraEmailSubscriptionsChangedLogEntry {
        OneToOneField logentry_ptr PK
        CharField email
        JSONField changes
    }
    MemberExtraEmailUpdatedLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField old_values
        HStoreField new_values
    }
    MemberPickupLocation {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        ForeignKey pickup_location FK
        DateField valid_from
    }
    MemberUnsubscribedFromMailingListsLogEntry {
        OneToOneField logentry_ptr PK
        JSONField removals
    }
    OrderFeedback {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        ForeignKey waiting_list_entry FK
        TextField feedback_text
    }
    Payment {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        DateField due_date
        ForeignKey mandate_ref FK
        DecimalField amount
        CharField status
        ForeignKey transaction FK
        BooleanField excluded_from_export
        CharField type
        DateField subscription_payment_range_start
        DateField subscription_payment_range_end
        ForeignKey pickup_location FK
        ForeignKey coop_share_transaction FK
        ForeignKey association_deposit_transaction FK
        PositiveSmallIntegerField instalment_number
        TextField calculation_explanation
    }
    PaymentTransaction {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey csv_file FK
        ForeignKey xml_file FK
        CharField type
        DateField month
    }
    PickupLocation {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        TextField name
        DecimalField latitude
        DecimalField longitude
        CharField street
        CharField street_2
        CharField postcode
        CharField city
        CharField info
        CharField access_code
        CharField messenger_group_link
        CharField contact_name
        CharField photo_link
        ForeignKey location_route FK
        CharField route_info
        DateField start_date
        DateField end_date
        BooleanField show_details_in_basket_totals_export
        BooleanField is_home_delivery
        BooleanField hidden_in_bestell_wizard
    }
    PickupLocationCapability {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey product_type FK
        PositiveSmallIntegerField max_capacity
        ForeignKey pickup_location FK
    }
    PickupLocationOpeningTime {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey pickup_location FK
        PositiveSmallIntegerField day_of_week
        TimeField open_time
        TimeField close_time
    }
    Product {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey type FK
        CharField name
        BooleanField deleted
        BooleanField base
        TextField description_in_bestellwizard
        CharField url_of_image_in_bestellwizard
        PositiveIntegerField capacity
        IntegerField min_coop_shares
        BooleanField hidden_in_bestell_wizard
        CharField solidarity_choices
    }
    ProductCapacity {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey period FK
        ForeignKey product_type FK
        DecimalField capacity
    }
    ProductPrice {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey product FK
        DecimalField price
        DecimalField size
        DateField valid_from
    }
    ProductType {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField name
        CharField delivery_cycle
        CharField contract_link
        CharField icon_link
        BooleanField single_subscription_only
        BooleanField is_affected_by_jokers
        BooleanField subscriptions_have_end_dates
        BooleanField must_be_subscribed_to
        TextField description_bestellwizard_short
        TextField description_bestellwizard_long
        IntegerField order_in_bestellwizard
        BooleanField force_waiting_list
        CharField title_bestellwizard_intro
        CharField title_bestellwizard_product_choice
        CharField background_image_in_bestellwizard
    }
    QuestionaireCancellationReasonResponse {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        CharField reason
        BooleanField custom
        DateTimeField timestamp "auto_now_add"
    }
    QuestionaireTrafficSourceOption {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField name
    }
    QuestionaireTrafficSourceResponse {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        DateTimeField timestamp "auto_now_add"
        ManyToManyField sources
    }
    ReceivedCoopSharesLogEntry {
        OneToOneField transfercoopshareslogentry_ptr PK
    }
    ScheduledTask {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField task_function
        JSONField task_args
        JSONField task_kwargs
        DateTimeField eta
        CharField status
        TextField error_message
    }
    Subscription {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        DateTimeField admin_confirmed
        DateTimeField auto_confirmed
        ForeignKey member FK
        ForeignKey product FK
        ForeignKey period FK
        PositiveSmallIntegerField quantity
        DateField start_date
        DateField end_date
        DateTimeField cancellation_ts
        ForeignKey mandate_ref FK
        DateTimeField consent_ts
        DateTimeField withdrawal_consent_ts
        BooleanField trial_disabled
        DateField trial_end_date_override
        DecimalField price_override
        CharField price_mode
        IntegerField notice_period_duration
        CharField notice_period_unit
        DateTimeField cancellation_admin_confirmed
    }
    SubscriptionChangeLogEntry {
        OneToOneField logentry_ptr PK
        CharField change_type
        CharField subscriptions
        DateTimeField admin_confirmed
    }
    TaxRate {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey product_type FK
        FloatField tax_rate
        DateField valid_from
    }
    TransferCoopSharesLogEntry {
        OneToOneField logentry_ptr PK
        ForeignKey target_member FK
        PositiveSmallIntegerField quantity
    }
    WaitingListEntry {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        CharField first_name
        CharField last_name
        CharField phone_number
        CharField email
        CharField street
        CharField street_2
        CharField postcode
        CharField city
        CharField country
        CharField pseudonym
        DateTimeField privacy_consent
        PositiveSmallIntegerField number_of_coop_shares
        DateField desired_start_date
        TextField comment
        CharField category
        UUIDField confirmation_link_key
        DateTimeField link_sent_date
        BooleanField delivery_same_as_billing_address
        CharField delivery_street
        CharField delivery_street_2
        CharField delivery_postcode
        CharField delivery_city
        CharField delivery_country
        CharField delivery_drop_off_location
    }
    WaitingListPickupLocationWish {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey waiting_list_entry FK
        ForeignKey pickup_location FK
        PositiveSmallIntegerField priority
    }
    WaitingListProductWish {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey waiting_list_entry FK
        ForeignKey product FK
        PositiveSmallIntegerField quantity
    }
    Member ||--o{ CoopShareTransaction : "member DO_NOTHING"
    MandateReference |o--o{ CoopShareTransaction : "mandate_ref DO_NOTHING"
    Member |o--o{ CoopShareTransaction : "transfer_member DO_NOTHING"
    Member ||--o{ Deliveries : "member DO_NOTHING"
    PickupLocation ||--o{ Deliveries : "pickup_location DO_NOTHING"
    ProductType |o--o{ DeliveryExceptionPeriod : "product_type CASCADE"
    LogEntry ||--o| EditFuturePaymentLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ MandateReference : "member DO_NOTHING"
    TapirUser ||--o| Member : "tapiruser_ptr CASCADE"
    Member ||--o{ MemberExtraEmail : "member CASCADE"
    LogEntry ||--o| MemberExtraEmailConfirmedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberExtraEmailCreatedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberExtraEmailDeletedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberExtraEmailSubscriptionsChangedLogEntry : "logentry_ptr CASCADE"
    LogEntry ||--o| MemberExtraEmailUpdatedLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ MemberPickupLocation : "member CASCADE"
    PickupLocation |o--o{ MemberPickupLocation : "pickup_location PROTECT"
    LogEntry ||--o| MemberUnsubscribedFromMailingListsLogEntry : "logentry_ptr CASCADE"
    Member |o--o{ OrderFeedback : "member CASCADE"
    WaitingListEntry |o--o{ OrderFeedback : "waiting_list_entry CASCADE"
    MandateReference ||--o{ Payment : "mandate_ref DO_NOTHING"
    PaymentTransaction |o--o{ Payment : "transaction DO_NOTHING"
    PickupLocation |o--o{ Payment : "pickup_location DO_NOTHING"
    CoopShareTransaction |o--o{ Payment : "coop_share_transaction SET_NULL"
    AssociationDepositTransaction |o--o{ Payment : "association_deposit_transaction SET_NULL"
    ExportedFile ||--o{ PaymentTransaction : "csv_file PROTECT"
    ExportedFile |o--o{ PaymentTransaction : "xml_file PROTECT"
    LocationRoute |o--o{ PickupLocation : "location_route SET_NULL"
    ProductType ||--o{ PickupLocationCapability : "product_type CASCADE"
    PickupLocation ||--o{ PickupLocationCapability : "pickup_location CASCADE"
    PickupLocation ||--o{ PickupLocationOpeningTime : "pickup_location CASCADE"
    ProductType ||--o{ Product : "type DO_NOTHING"
    GrowingPeriod ||--o{ ProductCapacity : "period CASCADE"
    ProductType ||--o{ ProductCapacity : "product_type CASCADE"
    Product ||--o{ ProductPrice : "product DO_NOTHING"
    Member |o--o{ QuestionaireCancellationReasonResponse : "member DO_NOTHING"
    Member |o--o{ QuestionaireTrafficSourceResponse : "member DO_NOTHING"
    QuestionaireTrafficSourceResponse }o--o{ QuestionaireTrafficSourceOption : "sources"
    TransferCoopSharesLogEntry ||--o| ReceivedCoopSharesLogEntry : "transfercoopshareslogentry_ptr CASCADE"
    Member ||--o{ Subscription : "member DO_NOTHING"
    Product ||--o{ Subscription : "product DO_NOTHING"
    GrowingPeriod |o--o{ Subscription : "period DO_NOTHING"
    MandateReference ||--o{ Subscription : "mandate_ref DO_NOTHING"
    LogEntry ||--o| SubscriptionChangeLogEntry : "logentry_ptr CASCADE"
    ProductType ||--o{ TaxRate : "product_type CASCADE"
    LogEntry ||--o| TransferCoopSharesLogEntry : "logentry_ptr CASCADE"
    Member ||--o{ TransferCoopSharesLogEntry : "target_member DO_NOTHING"
    Member |o--o{ WaitingListEntry : "member PROTECT"
    WaitingListEntry ||--o{ WaitingListPickupLocationWish : "waiting_list_entry CASCADE"
    PickupLocation ||--o{ WaitingListPickupLocationWish : "pickup_location DO_NOTHING"
    WaitingListEntry ||--o{ WaitingListProductWish : "waiting_list_entry CASCADE"
    Product ||--o{ WaitingListProductWish : "product DO_NOTHING"
```

## Class diagram

```mermaid
classDiagram
    class CoopShareTransaction {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +DateTimeField admin_confirmed
        +DateTimeField auto_confirmed
        +CharField transaction_type
        +ForeignKey member
        +SmallIntegerField quantity
        +DecimalField share_price
        +DateTimeField timestamp
        +DateField valid_at
        +ForeignKey mandate_ref
        +ForeignKey transfer_member
    }
    class Deliveries {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +DateField delivery_date
        +ForeignKey pickup_location
    }
    class DeliveryExceptionPeriod {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +DateField start_date
        +DateField end_date
        +ForeignKey product_type
        +CharField comment
    }
    class EditFuturePaymentLogEntry {
        +HStoreField old_values
        +HStoreField new_values
        +CharField comment
    }
    class ExportedFile {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField name
        +CharField type
        +BinaryField file
    }
    class GrowingPeriod {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +DateField start_date
        +DateField end_date
        +ArrayField weeks_without_delivery
        +IntegerField max_jokers_per_member
        +CharField joker_restrictions
        +BooleanField is_available_in_bestell_wizard
    }
    class LocationRoute {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +TextField name
    }
    class MandateReference {
        +CharField ref
        +ForeignKey member
        +DateTimeField start_ts
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
    }
    class Member {
        +CharField account_owner
        +CharField iban
        +DateTimeField sepa_consent
        +DateTimeField withdrawal_consent
        +DateTimeField privacy_consent
        +DateTimeField created_at auto_now_add
        +IntegerField member_no
        +BooleanField is_student
        +CharField pseudonym
        +BooleanField has_received_membership_started_mail
        +BooleanField delivery_same_as_billing_address
        +CharField delivery_street
        +CharField delivery_street_2
        +CharField delivery_postcode
        +CharField delivery_city
        +CharField delivery_country
        +CharField delivery_drop_off_location
    }
    class MemberExtraEmail {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +CharField email
        +CharField first_name
        +CharField last_name
        +DateTimeField confirmed_on
        +BooleanField receives_direct_mails
    }
    class MemberExtraEmailConfirmedLogEntry {
        +CharField email
    }
    class MemberExtraEmailCreatedLogEntry {
        +CharField email
        +CharField first_name
        +CharField last_name
    }
    class MemberExtraEmailDeletedLogEntry {
        +CharField email
    }
    class MemberExtraEmailSubscriptionsChangedLogEntry {
        +CharField email
        +JSONField changes
    }
    class MemberExtraEmailUpdatedLogEntry {
        +HStoreField old_values
        +HStoreField new_values
    }
    class MemberPickupLocation {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +ForeignKey pickup_location
        +DateField valid_from
    }
    class MemberUnsubscribedFromMailingListsLogEntry {
        +JSONField removals
    }
    class OrderFeedback {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +ForeignKey waiting_list_entry
        +TextField feedback_text
    }
    class Payment {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +DateField due_date
        +ForeignKey mandate_ref
        +DecimalField amount
        +CharField status
        +ForeignKey transaction
        +BooleanField excluded_from_export
        +CharField type
        +DateField subscription_payment_range_start
        +DateField subscription_payment_range_end
        +ForeignKey pickup_location
        +ForeignKey coop_share_transaction
        +ForeignKey association_deposit_transaction
        +PositiveSmallIntegerField instalment_number
        +TextField calculation_explanation
    }
    class PaymentTransaction {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey csv_file
        +ForeignKey xml_file
        +CharField type
        +DateField month
    }
    class PickupLocation {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +TextField name
        +DecimalField latitude
        +DecimalField longitude
        +CharField street
        +CharField street_2
        +CharField postcode
        +CharField city
        +CharField info
        +CharField access_code
        +CharField messenger_group_link
        +CharField contact_name
        +CharField photo_link
        +ForeignKey location_route
        +CharField route_info
        +DateField start_date
        +DateField end_date
        +BooleanField show_details_in_basket_totals_export
        +BooleanField is_home_delivery
        +BooleanField hidden_in_bestell_wizard
    }
    class PickupLocationCapability {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey product_type
        +PositiveSmallIntegerField max_capacity
        +ForeignKey pickup_location
    }
    class PickupLocationOpeningTime {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey pickup_location
        +PositiveSmallIntegerField day_of_week
        +TimeField open_time
        +TimeField close_time
    }
    class Product {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey type
        +CharField name
        +BooleanField deleted
        +BooleanField base
        +TextField description_in_bestellwizard
        +CharField url_of_image_in_bestellwizard
        +PositiveIntegerField capacity
        +IntegerField min_coop_shares
        +BooleanField hidden_in_bestell_wizard
        +CharField solidarity_choices
    }
    class ProductCapacity {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey period
        +ForeignKey product_type
        +DecimalField capacity
    }
    class ProductPrice {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey product
        +DecimalField price
        +DecimalField size
        +DateField valid_from
    }
    class ProductType {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField name
        +CharField delivery_cycle
        +CharField contract_link
        +CharField icon_link
        +BooleanField single_subscription_only
        +BooleanField is_affected_by_jokers
        +BooleanField subscriptions_have_end_dates
        +BooleanField must_be_subscribed_to
        +TextField description_bestellwizard_short
        +TextField description_bestellwizard_long
        +IntegerField order_in_bestellwizard
        +BooleanField force_waiting_list
        +CharField title_bestellwizard_intro
        +CharField title_bestellwizard_product_choice
        +CharField background_image_in_bestellwizard
    }
    class QuestionaireCancellationReasonResponse {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +CharField reason
        +BooleanField custom
        +DateTimeField timestamp auto_now_add
    }
    class QuestionaireTrafficSourceOption {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField name
    }
    class QuestionaireTrafficSourceResponse {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +DateTimeField timestamp auto_now_add
        +ManyToManyField sources
    }
    class ReceivedCoopSharesLogEntry
    class ScheduledTask {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField task_function
        +JSONField task_args
        +JSONField task_kwargs
        +DateTimeField eta
        +CharField status
        +TextField error_message
    }
    class Subscription {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +DateTimeField admin_confirmed
        +DateTimeField auto_confirmed
        +ForeignKey member
        +ForeignKey product
        +ForeignKey period
        +PositiveSmallIntegerField quantity
        +DateField start_date
        +DateField end_date
        +DateTimeField cancellation_ts
        +ForeignKey mandate_ref
        +DateTimeField consent_ts
        +DateTimeField withdrawal_consent_ts
        +BooleanField trial_disabled
        +DateField trial_end_date_override
        +DecimalField price_override
        +CharField price_mode
        +IntegerField notice_period_duration
        +CharField notice_period_unit
        +DateTimeField cancellation_admin_confirmed
    }
    class SubscriptionChangeLogEntry {
        +CharField change_type
        +CharField subscriptions
        +DateTimeField admin_confirmed
    }
    class TaxRate {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey product_type
        +FloatField tax_rate
        +DateField valid_from
    }
    class TransferCoopSharesLogEntry {
        +ForeignKey target_member
        +PositiveSmallIntegerField quantity
    }
    class WaitingListEntry {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +CharField first_name
        +CharField last_name
        +CharField phone_number
        +CharField email
        +CharField street
        +CharField street_2
        +CharField postcode
        +CharField city
        +CharField country
        +CharField pseudonym
        +DateTimeField privacy_consent
        +PositiveSmallIntegerField number_of_coop_shares
        +DateField desired_start_date
        +TextField comment
        +CharField category
        +UUIDField confirmation_link_key
        +DateTimeField link_sent_date
        +BooleanField delivery_same_as_billing_address
        +CharField delivery_street
        +CharField delivery_street_2
        +CharField delivery_postcode
        +CharField delivery_city
        +CharField delivery_country
        +CharField delivery_drop_off_location
        +post_save()
        +post_delete()
    }
    class WaitingListPickupLocationWish {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey waiting_list_entry
        +ForeignKey pickup_location
        +PositiveSmallIntegerField priority
    }
    class WaitingListProductWish {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey waiting_list_entry
        +ForeignKey product
        +PositiveSmallIntegerField quantity
    }
    CoopShareTransaction "*" --> "1" Member : member DO_NOTHING
    CoopShareTransaction "*" --> "0..1" MandateReference : mandate_ref DO_NOTHING
    CoopShareTransaction "*" --> "0..1" Member : transfer_member DO_NOTHING
    Deliveries "*" --> "1" Member : member DO_NOTHING
    Deliveries "*" --> "1" PickupLocation : pickup_location DO_NOTHING
    DeliveryExceptionPeriod "*" --> "0..1" ProductType : product_type CASCADE
    LogEntry <|-- EditFuturePaymentLogEntry
    MandateReference "*" --> "1" Member : member DO_NOTHING
    TapirUser <|-- Member
    MemberExtraEmail "*" --> "1" Member : member CASCADE
    LogEntry <|-- MemberExtraEmailConfirmedLogEntry
    LogEntry <|-- MemberExtraEmailCreatedLogEntry
    LogEntry <|-- MemberExtraEmailDeletedLogEntry
    LogEntry <|-- MemberExtraEmailSubscriptionsChangedLogEntry
    LogEntry <|-- MemberExtraEmailUpdatedLogEntry
    MemberPickupLocation "*" --> "1" Member : member CASCADE
    MemberPickupLocation "*" --> "0..1" PickupLocation : pickup_location PROTECT
    LogEntry <|-- MemberUnsubscribedFromMailingListsLogEntry
    OrderFeedback "*" --> "0..1" Member : member CASCADE
    OrderFeedback "*" --> "0..1" WaitingListEntry : waiting_list_entry CASCADE
    Payment "*" --> "1" MandateReference : mandate_ref DO_NOTHING
    Payment "*" --> "0..1" PaymentTransaction : transaction DO_NOTHING
    Payment "*" --> "0..1" PickupLocation : pickup_location DO_NOTHING
    Payment "*" --> "0..1" CoopShareTransaction : coop_share_transaction SET_NULL
    Payment "*" --> "0..1" AssociationDepositTransaction : association_deposit_transaction SET_NULL
    PaymentTransaction "*" --> "1" ExportedFile : csv_file PROTECT
    PaymentTransaction "*" --> "0..1" ExportedFile : xml_file PROTECT
    PickupLocation "*" --> "0..1" LocationRoute : location_route SET_NULL
    PickupLocationCapability "*" --> "1" ProductType : product_type CASCADE
    PickupLocationCapability "*" --> "1" PickupLocation : pickup_location CASCADE
    PickupLocationOpeningTime "*" --> "1" PickupLocation : pickup_location CASCADE
    Product "*" --> "1" ProductType : type DO_NOTHING
    ProductCapacity "*" --> "1" GrowingPeriod : period CASCADE
    ProductCapacity "*" --> "1" ProductType : product_type CASCADE
    ProductPrice "*" --> "1" Product : product DO_NOTHING
    QuestionaireCancellationReasonResponse "*" --> "0..1" Member : member DO_NOTHING
    QuestionaireTrafficSourceResponse "*" --> "0..1" Member : member DO_NOTHING
    QuestionaireTrafficSourceResponse "*" --> "*" QuestionaireTrafficSourceOption : sources
    TransferCoopSharesLogEntry <|-- ReceivedCoopSharesLogEntry
    Subscription "*" --> "1" Member : member DO_NOTHING
    Subscription "*" --> "1" Product : product DO_NOTHING
    Subscription "*" --> "0..1" GrowingPeriod : period DO_NOTHING
    Subscription "*" --> "1" MandateReference : mandate_ref DO_NOTHING
    LogEntry <|-- SubscriptionChangeLogEntry
    TaxRate "*" --> "1" ProductType : product_type CASCADE
    LogEntry <|-- TransferCoopSharesLogEntry
    TransferCoopSharesLogEntry "*" --> "1" Member : target_member DO_NOTHING
    WaitingListEntry "*" --> "0..1" Member : member PROTECT
    WaitingListPickupLocationWish "*" --> "1" WaitingListEntry : waiting_list_entry CASCADE
    WaitingListPickupLocationWish "*" --> "1" PickupLocation : pickup_location DO_NOTHING
    WaitingListProductWish "*" --> "1" WaitingListEntry : waiting_list_entry CASCADE
    WaitingListProductWish "*" --> "1" Product : product DO_NOTHING
```
