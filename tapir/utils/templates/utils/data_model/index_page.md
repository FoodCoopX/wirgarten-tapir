{% autoescape off %}# Data model

Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

## References between apps

Each arrow counts the relations from the models of one app to the models of another, by on_delete behaviour. `inherits` is multi-table inheritance.

```mermaid
{{ app_dependency_diagram }}
```

## Entity relationships across apps

Only the models and relations that cross an app boundary.

```mermaid
{{ cross_app_er_diagram }}
```

## Classes across apps

The same models as UML classes, grouped by app. Methods are triggers, see below.

```mermaid
{{ cross_app_class_diagram }}
```

## Triggers

Code that runs when an object is saved or deleted: signal receivers and overridden `save()`/`delete()` methods. Subclasses inherit overridden methods.

| App | Model | Trigger | Handler |
|---|---|---|---|
{% for row in triggers %}| {{ row.app_label }} | {{ row.model_name }} | {{ row.trigger }} | `{{ row.handler }}` |
{% endfor %}
Timestamps that Django sets automatically:

{% for row in timestamps %}- `{{ row.trigger }}`: {{ row.field_names }}
{% endfor %}
## Pages per app

All fields of each model; relations to models of other apps are drawn too.

{% for row in app_pages %}- [{{ row.app_label }}]({{ row.app_label }}.md): {{ row.model_names }}
{% endfor %}{% endautoescape %}
