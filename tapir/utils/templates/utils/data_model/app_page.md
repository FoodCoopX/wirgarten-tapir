{% autoescape off %}# {{ app_label }}

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

## Entity relationship diagram

```mermaid
{{ er_diagram }}
```

## Class diagram

```mermaid
{{ class_diagram }}
```
{% endautoescape %}