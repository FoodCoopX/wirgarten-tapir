from django.apps import AppConfig
from django.db import models

from tapir.utils.services.data_model_introspector import DataModelIntrospector


class MermaidErDiagramBuilder:
    """Draws the models as tables, the way the database sees them: keys, columns and
    relations with their cardinality and on_delete behaviour."""

    @classmethod
    def build_diagram(cls, app_models: list[type[models.Model]]) -> str:
        lines = ["erDiagram"]
        for model in app_models:
            lines.append(f"    {model.__name__} {{")
            for field in model._meta.local_fields:
                lines.append(f"        {cls._build_attribute(field)}")
            for field in model._meta.local_many_to_many:
                lines.append(f"        {field.get_internal_type()} {field.name}")
            lines.append("    }")
        for model in app_models:
            for field in DataModelIntrospector.get_relations(model):
                lines.append(f"    {cls._build_relation(model, field)}")
        return "\n".join(lines)

    @classmethod
    def build_cross_app_diagram(cls, app_configs: list[AppConfig]) -> str:
        lines = ["erDiagram"]
        for model, field in DataModelIntrospector.get_cross_app_relations(app_configs):
            lines.append(f"    {cls._build_relation(model, field)}")
        return "\n".join(lines)

    @staticmethod
    def _build_attribute(field: models.Field) -> str:
        if field.primary_key:
            key = " PK"
        elif field.is_relation:
            key = " FK"
        elif field.unique:
            key = " UK"
        else:
            key = ""
        timestamp_trigger = DataModelIntrospector.get_timestamp_trigger(field)
        comment = f' "{timestamp_trigger}"' if timestamp_trigger else ""
        return f"{field.get_internal_type()} {field.name}{key}{comment}"

    @staticmethod
    def _build_relation(model: type[models.Model], field: models.Field) -> str:
        target = field.related_model.__name__
        label = DataModelIntrospector.get_relation_label(field)
        if field.many_to_many:
            return f'{model.__name__} }}o--o{{ {target} : "{label}"'
        target_cardinality = "|o" if field.null else "||"
        source_cardinality = "o|" if field.one_to_one else "o{"
        return f'{target} {target_cardinality}--{source_cardinality} {model.__name__} : "{label}"'
