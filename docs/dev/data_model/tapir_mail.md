# tapir_mail

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [EmailConfiguration](#emailconfiguration), [EmailConfigurationDispatch](#emailconfigurationdispatch), [EmailConfigurationVersion](#emailconfigurationversion), [EmailDispatch](#emaildispatch), [EmailTemplate](#emailtemplate), [ExternalRecipient](#externalrecipient), [ExternalRecipientConfirmation](#externalrecipientconfirmation), [InternalRecipientCategoryRegistration](#internalrecipientcategoryregistration), [MailCategory](#mailcategory), [StaticSegment](#staticsegment), [StaticSegmentRecipient](#staticsegmentrecipient)

## References between apps

References to:

- [wirgarten](wirgarten.md): CASCADE 2

Not referenced by other apps.

## Entity relationship diagram

```mermaid
erDiagram
    EmailConfiguration {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField name UK
        TextField description
    }
    EmailConfigurationDispatch {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey email_configuration_version FK
        DateTimeField scheduled_time
        BooleanField is_sent
        JSONField override_recipients
        JSONField additional_tokens
    }
    EmailConfigurationVersion {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        TextField content
        CharField subject
        ForeignKey email_configuration FK
        CharField status
        JSONField triggers
        ArrayField dynamic_segments_additive
        ArrayField dynamic_segments_subtractive
        ForeignKey layout_template FK
        BooleanField layout_enabled
        ManyToManyField static_segments_additive
        ManyToManyField static_segments_subtractive
        ManyToManyField mail_categories_additive
    }
    EmailDispatch {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey email_configuration_dispatch FK
        CharField recipient
        JSONField recipient_tokens
        JSONField additional_tokens
        DateTimeField sent_time
        DateTimeField opened_time
        TextField error_message
        TextField bounce_message
        CharField bounce_type
        SmallIntegerField smtp_response_code
        TextField smtp_response_message
        DateTimeField dsn_delivered_time
        OneToOneField next_retry FK
        ForeignKey email_configuration_version FK
        DateTimeField not_before
        BooleanField is_automatic_retry
    }
    EmailTemplate {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField name UK
        TextField content
        CharField template_type
        BooleanField is_default_layout
    }
    ExternalRecipient {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField email
        CharField first_name
    }
    ExternalRecipientConfirmation {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey external_recipient FK
        ForeignKey mail_category FK
        DateTimeField confirmed_at
        UUIDField confirmation_secret
    }
    InternalRecipientCategoryRegistration {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey member FK
        ForeignKey member_extra_email FK
        ForeignKey mail_category FK
        BooleanField is_registered
    }
    MailCategory {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField name UK
        CharField mode
        BooleanField available_for_external_recipients
        OneToOneField static_segment FK
        CharField dynamic_segment_name
    }
    StaticSegment {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField name UK
    }
    StaticSegmentRecipient {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey segment FK
        CharField first_name
        CharField last_name
        CharField email
        JSONField custom_data
    }
    EmailConfigurationVersion ||--o{ EmailConfigurationDispatch : "email_configuration_version CASCADE"
    EmailConfiguration ||--o{ EmailConfigurationVersion : "email_configuration CASCADE"
    EmailTemplate |o--o{ EmailConfigurationVersion : "layout_template SET_NULL"
    EmailConfigurationVersion }o--o{ StaticSegment : "static_segments_additive"
    EmailConfigurationVersion }o--o{ StaticSegment : "static_segments_subtractive"
    EmailConfigurationVersion }o--o{ MailCategory : "mail_categories_additive"
    EmailConfigurationDispatch ||--o{ EmailDispatch : "email_configuration_dispatch CASCADE"
    EmailDispatch |o--o| EmailDispatch : "next_retry SET_NULL"
    EmailConfigurationVersion |o--o{ EmailDispatch : "email_configuration_version SET_NULL"
    ExternalRecipient ||--o{ ExternalRecipientConfirmation : "external_recipient CASCADE"
    MailCategory ||--o{ ExternalRecipientConfirmation : "mail_category CASCADE"
    Member |o--o{ InternalRecipientCategoryRegistration : "member CASCADE"
    MemberExtraEmail |o--o{ InternalRecipientCategoryRegistration : "member_extra_email CASCADE"
    MailCategory ||--o{ InternalRecipientCategoryRegistration : "mail_category CASCADE"
    StaticSegment ||--o| MailCategory : "static_segment PROTECT"
    StaticSegment ||--o{ StaticSegmentRecipient : "segment CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class EmailConfiguration {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField name
        +TextField description
    }
    class EmailConfigurationDispatch {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey email_configuration_version
        +DateTimeField scheduled_time
        +BooleanField is_sent
        +JSONField override_recipients
        +JSONField additional_tokens
    }
    class EmailConfigurationVersion {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +TextField content
        +CharField subject
        +ForeignKey email_configuration
        +CharField status
        +JSONField triggers
        +ArrayField dynamic_segments_additive
        +ArrayField dynamic_segments_subtractive
        +ForeignKey layout_template
        +BooleanField layout_enabled
        +ManyToManyField static_segments_additive
        +ManyToManyField static_segments_subtractive
        +ManyToManyField mail_categories_additive
    }
    class EmailDispatch {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey email_configuration_dispatch
        +CharField recipient
        +JSONField recipient_tokens
        +JSONField additional_tokens
        +DateTimeField sent_time
        +DateTimeField opened_time
        +TextField error_message
        +TextField bounce_message
        +CharField bounce_type
        +SmallIntegerField smtp_response_code
        +TextField smtp_response_message
        +DateTimeField dsn_delivered_time
        +OneToOneField next_retry
        +ForeignKey email_configuration_version
        +DateTimeField not_before
        +BooleanField is_automatic_retry
    }
    class EmailTemplate {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField name
        +TextField content
        +CharField template_type
        +BooleanField is_default_layout
    }
    class ExternalRecipient {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField email
        +CharField first_name
    }
    class ExternalRecipientConfirmation {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey external_recipient
        +ForeignKey mail_category
        +DateTimeField confirmed_at
        +UUIDField confirmation_secret
    }
    class InternalRecipientCategoryRegistration {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey member
        +ForeignKey member_extra_email
        +ForeignKey mail_category
        +BooleanField is_registered
    }
    class MailCategory {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField name
        +CharField mode
        +BooleanField available_for_external_recipients
        +OneToOneField static_segment
        +CharField dynamic_segment_name
    }
    class StaticSegment {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField name
    }
    class StaticSegmentRecipient {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey segment
        +CharField first_name
        +CharField last_name
        +CharField email
        +JSONField custom_data
    }
    EmailConfigurationDispatch "*" --> "1" EmailConfigurationVersion : email_configuration_version CASCADE
    EmailConfigurationVersion "*" --> "1" EmailConfiguration : email_configuration CASCADE
    EmailConfigurationVersion "*" --> "0..1" EmailTemplate : layout_template SET_NULL
    EmailConfigurationVersion "*" --> "*" StaticSegment : static_segments_additive
    EmailConfigurationVersion "*" --> "*" StaticSegment : static_segments_subtractive
    EmailConfigurationVersion "*" --> "*" MailCategory : mail_categories_additive
    EmailDispatch "*" --> "1" EmailConfigurationDispatch : email_configuration_dispatch CASCADE
    EmailDispatch "0..1" --> "0..1" EmailDispatch : next_retry SET_NULL
    EmailDispatch "*" --> "0..1" EmailConfigurationVersion : email_configuration_version SET_NULL
    ExternalRecipientConfirmation "*" --> "1" ExternalRecipient : external_recipient CASCADE
    ExternalRecipientConfirmation "*" --> "1" MailCategory : mail_category CASCADE
    InternalRecipientCategoryRegistration "*" --> "0..1" Member : member CASCADE
    InternalRecipientCategoryRegistration "*" --> "0..1" MemberExtraEmail : member_extra_email CASCADE
    InternalRecipientCategoryRegistration "*" --> "1" MailCategory : mail_category CASCADE
    MailCategory "0..1" --> "1" StaticSegment : static_segment PROTECT
    StaticSegmentRecipient "*" --> "1" StaticSegment : segment CASCADE
    click EmailConfiguration href "#emailconfiguration"
    click EmailConfigurationDispatch href "#emailconfigurationdispatch"
    click EmailConfigurationVersion href "#emailconfigurationversion"
    click EmailDispatch href "#emaildispatch"
    click EmailTemplate href "#emailtemplate"
    click ExternalRecipient href "#externalrecipient"
    click ExternalRecipientConfirmation href "#externalrecipientconfirmation"
    click InternalRecipientCategoryRegistration href "#internalrecipientcategoryregistration"
    click MailCategory href "#mailcategory"
    click Member href "../wirgarten/#member"
    click MemberExtraEmail href "../wirgarten/#memberextraemail"
    click StaticSegment href "#staticsegment"
    click StaticSegmentRecipient href "#staticsegmentrecipient"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### EmailConfiguration

References no other model.

| Referenced by | Field | Kind |
|---|---|---|
| [EmailConfigurationVersion](#emailconfigurationversion) | email_configuration | CASCADE |

### EmailConfigurationDispatch

| Field | References | Kind |
|---|---|---|
| email_configuration_version | [EmailConfigurationVersion](#emailconfigurationversion) | CASCADE |

| Referenced by | Field | Kind |
|---|---|---|
| [EmailDispatch](#emaildispatch) | email_configuration_dispatch | CASCADE |

### EmailConfigurationVersion

| Field | References | Kind |
|---|---|---|
| email_configuration | [EmailConfiguration](#emailconfiguration) | CASCADE |
| layout_template | [EmailTemplate](#emailtemplate) | SET_NULL |
| static_segments_additive | [StaticSegment](#staticsegment) | M2M |
| static_segments_subtractive | [StaticSegment](#staticsegment) | M2M |
| mail_categories_additive | [MailCategory](#mailcategory) | M2M |

| Referenced by | Field | Kind |
|---|---|---|
| [EmailConfigurationDispatch](#emailconfigurationdispatch) | email_configuration_version | CASCADE |
| [EmailDispatch](#emaildispatch) | email_configuration_version | SET_NULL |

### EmailDispatch

| Field | References | Kind |
|---|---|---|
| email_configuration_dispatch | [EmailConfigurationDispatch](#emailconfigurationdispatch) | CASCADE |
| next_retry | [EmailDispatch](#emaildispatch) | SET_NULL |
| email_configuration_version | [EmailConfigurationVersion](#emailconfigurationversion) | SET_NULL |

| Referenced by | Field | Kind |
|---|---|---|
| [EmailDispatch](#emaildispatch) | next_retry | SET_NULL |

### EmailTemplate

References no other model.

| Referenced by | Field | Kind |
|---|---|---|
| [EmailConfigurationVersion](#emailconfigurationversion) | layout_template | SET_NULL |

### ExternalRecipient

References no other model.

| Referenced by | Field | Kind |
|---|---|---|
| [ExternalRecipientConfirmation](#externalrecipientconfirmation) | external_recipient | CASCADE |

### ExternalRecipientConfirmation

| Field | References | Kind |
|---|---|---|
| external_recipient | [ExternalRecipient](#externalrecipient) | CASCADE |
| mail_category | [MailCategory](#mailcategory) | CASCADE |

Not referenced by other models.

### InternalRecipientCategoryRegistration

| Field | References | Kind |
|---|---|---|
| member | [wirgarten.Member](wirgarten.md#member) | CASCADE |
| member_extra_email | [wirgarten.MemberExtraEmail](wirgarten.md#memberextraemail) | CASCADE |
| mail_category | [MailCategory](#mailcategory) | CASCADE |

Not referenced by other models.

### MailCategory

| Field | References | Kind |
|---|---|---|
| static_segment | [StaticSegment](#staticsegment) | PROTECT |

| Referenced by | Field | Kind |
|---|---|---|
| [EmailConfigurationVersion](#emailconfigurationversion) | mail_categories_additive | M2M |
| [ExternalRecipientConfirmation](#externalrecipientconfirmation) | mail_category | CASCADE |
| [InternalRecipientCategoryRegistration](#internalrecipientcategoryregistration) | mail_category | CASCADE |

### StaticSegment

References no other model.

| Referenced by | Field | Kind |
|---|---|---|
| [EmailConfigurationVersion](#emailconfigurationversion) | static_segments_additive | M2M |
| [EmailConfigurationVersion](#emailconfigurationversion) | static_segments_subtractive | M2M |
| [MailCategory](#mailcategory) | static_segment | PROTECT |
| [StaticSegmentRecipient](#staticsegmentrecipient) | segment | CASCADE |

### StaticSegmentRecipient

| Field | References | Kind |
|---|---|---|
| segment | [StaticSegment](#staticsegment) | CASCADE |

Not referenced by other models.
