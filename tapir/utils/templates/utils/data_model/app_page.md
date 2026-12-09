{% autoescape off %}# {{ app_label }}

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: {% for model in models %}[{{ model.name }}](#{{ model.name|lower }}){% if not forloop.last %}, {% endif %}{% endfor %}

## References between apps

{% if references_to %}References to:

{% for row in references_to %}- [{{ row.app_label }}]({{ row.app_label }}.md): {{ row.relations }}
{% endfor %}
{% else %}No references to other apps.

{% endif %}{% if referenced_by %}Referenced by:

{% for row in referenced_by %}- [{{ row.app_label }}]({{ row.app_label }}.md): {{ row.relations }}
{% endfor %}
{% else %}Not referenced by other apps.

{% endif %}## Entity relationship diagram

```mermaid
{{ er_diagram }}
```

## Class diagram

```mermaid
{{ class_diagram }}
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

{% for model in models %}### {{ model.name }}

{% if model.outgoing %}| Field | References | Kind |
|---|---|---|
{% for relation in model.outgoing %}| {{ relation.field_name }} | {{ relation.target }} | {{ relation.kind }} |
{% endfor %}
{% else %}References no other model.

{% endif %}{% if model.incoming %}| Referenced by | Field | Kind |
|---|---|---|
{% for relation in model.incoming %}| {{ relation.source }} | {{ relation.field_name }} | {{ relation.kind }} |
{% endfor %}
{% else %}Not referenced by other models.

{% endif %}{% endfor %}{% endautoescape %}
