# accounts

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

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
```
