# accounts

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [EmailChangeRequest](#emailchangerequest), [TapirUser](#tapiruser), [UpdateTapirUserLogEntry](#updatetapiruserlogentry)

## References between apps

References to:

- [log](log.md): inherits 1

Referenced by:

- [log](log.md): CASCADE 1, PROTECT 1
- [wirgarten](wirgarten.md): inherits 1

## Entity relationship diagram

```mermaid
erDiagram
    EmailChangeRequest {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey user FK
        CharField new_email
        CharField secret
    }
    TapirUser {
        CharField password
        DateTimeField last_login
        BooleanField is_superuser
        CharField username UK
        BooleanField is_staff
        BooleanField is_active
        DateTimeField date_joined
        CharField id PK
        CharField keycloak_id UK
        CharField first_name
        CharField last_name
        CharField email
        CharField phone_number
        CharField phone_number_landline
        DateField birthdate
        CharField street
        CharField street_2
        CharField postcode
        CharField city
        CharField country
        CharField form_of_address
        CharField preferred_language
        ManyToManyField groups
        ManyToManyField user_permissions
    }
    UpdateTapirUserLogEntry {
        OneToOneField logentry_ptr PK
        HStoreField old_values
        HStoreField new_values
    }
    TapirUser ||--o{ EmailChangeRequest : "user DO_NOTHING"
    TapirUser }o--o{ Group : "groups"
    TapirUser }o--o{ Permission : "user_permissions"
    LogEntry ||--o| UpdateTapirUserLogEntry : "logentry_ptr CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class EmailChangeRequest {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey user
        +CharField new_email
        +CharField secret
    }
    class TapirUser {
        +CharField password
        +DateTimeField last_login
        +BooleanField is_superuser
        +CharField username
        +BooleanField is_staff
        +BooleanField is_active
        +DateTimeField date_joined
        +CharField id
        +CharField keycloak_id
        +CharField first_name
        +CharField last_name
        +CharField email
        +CharField phone_number
        +CharField phone_number_landline
        +DateField birthdate
        +CharField street
        +CharField street_2
        +CharField postcode
        +CharField city
        +CharField country
        +CharField form_of_address
        +CharField preferred_language
        +ManyToManyField groups
        +ManyToManyField user_permissions
    }
    class UpdateTapirUserLogEntry {
        +HStoreField old_values
        +HStoreField new_values
    }
    EmailChangeRequest "*" --> "1" TapirUser : user DO_NOTHING
    TapirUser "*" --> "*" Group : groups
    TapirUser "*" --> "*" Permission : user_permissions
    LogEntry <|-- UpdateTapirUserLogEntry
    click EmailChangeRequest href "#emailchangerequest"
    click LogEntry href "../log/#logentry"
    click TapirUser href "#tapiruser"
    click UpdateTapirUserLogEntry href "#updatetapiruserlogentry"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### EmailChangeRequest

| Field | References | Kind |
|---|---|---|
| user | [TapirUser](#tapiruser) | DO_NOTHING |

Not referenced by other models.

### TapirUser

| Field | References | Kind |
|---|---|---|
| groups | auth.Group | M2M |
| user_permissions | auth.Permission | M2M |

| Referenced by | Field | Kind |
|---|---|---|
| account.EmailAddress | user | CASCADE |
| [EmailChangeRequest](#emailchangerequest) | user | DO_NOTHING |
| authtoken.Token | user | CASCADE |
| django_drf_filepond.StoredUpload | uploaded_by | CASCADE |
| django_drf_filepond.TemporaryUpload | uploaded_by | CASCADE |
| django_drf_filepond.TemporaryUploadChunked | uploaded_by | CASCADE |
| [log.LogEntry](log.md#logentry) | actor | CASCADE |
| [log.LogEntry](log.md#logentry) | user | PROTECT |
| socialaccount.SocialAccount | user | CASCADE |
| [wirgarten.Member](wirgarten.md#member) | tapiruser_ptr | inherits |

### UpdateTapirUserLogEntry

| Field | References | Kind |
|---|---|---|
| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |

Not referenced by other models.
