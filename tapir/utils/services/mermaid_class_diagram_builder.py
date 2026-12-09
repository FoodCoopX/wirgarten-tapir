from collections.abc import Callable

from django.apps import AppConfig
from django.db import models

from tapir.utils.services.data_model_introspector import DataModelIntrospector

ModelUrlGetter = Callable[[type[models.Model]], str | None]


class MermaidClassDiagramBuilder:
    """Draws the models as UML classes, the way Django sees them: inheritance, fields as
    attributes and triggers (signal receivers, overridden save/delete) as methods.

    get_model_url returns the link of a class, or None for a class without link."""

    @classmethod
    def build_diagram(
        cls, app_models: list[type[models.Model]], get_model_url: ModelUrlGetter
    ) -> str:
        lines = ["classDiagram"]
        for model in app_models:
            fields = [
                field
                for field in model._meta.local_fields + model._meta.local_many_to_many
                if not DataModelIntrospector.is_parent_link(field)
            ]
            lines.extend(cls._build_class_block(model, fields=fields))
        drawn_models = set(app_models)
        for model in app_models:
            for parent in model._meta.parents:
                lines.append(f"    {parent.__name__} <|-- {model.__name__}")
                drawn_models.add(parent)
            for field in DataModelIntrospector.get_relations(model):
                if not DataModelIntrospector.is_parent_link(field):
                    lines.append(f"    {cls._build_relation(model, field)}")
                    drawn_models.add(field.related_model)
        lines.extend(cls._build_click_lines(drawn_models, get_model_url))
        return "\n".join(lines)

    @classmethod
    def build_cross_app_diagram(
        cls, app_configs: list[AppConfig], get_model_url: ModelUrlGetter
    ) -> str:
        cross_app_relations = DataModelIntrospector.get_cross_app_relations(app_configs)
        models_by_app: dict[str, set[type[models.Model]]] = {}
        for model, field in cross_app_relations:
            for involved_model in (model, field.related_model):
                models_by_app.setdefault(involved_model._meta.app_label, set()).add(
                    involved_model
                )

        lines = ["classDiagram"]
        for app_label in sorted(models_by_app):
            lines.append(f"    namespace {app_label} {{")
            for model in sorted(models_by_app[app_label], key=lambda m: m.__name__):
                lines.extend(
                    "    " + line for line in cls._build_class_block(model, fields=[])
                )
            lines.append("    }")
        for model, field in cross_app_relations:
            if DataModelIntrospector.is_parent_link(field):
                lines.append(
                    f"    {field.related_model.__name__} <|-- {model.__name__}"
                )
            else:
                lines.append(f"    {cls._build_relation(model, field)}")
        lines.extend(
            cls._build_click_lines(set().union(*models_by_app.values()), get_model_url)
        )
        return "\n".join(lines)

    @staticmethod
    def _build_click_lines(
        drawn_models: set[type[models.Model]], get_model_url: ModelUrlGetter
    ) -> list[str]:
        lines = []
        for model in sorted(drawn_models, key=lambda m: m.__name__):
            url = get_model_url(model)
            if url is not None:
                lines.append(f'    click {model.__name__} href "{url}"')
        return lines

    @classmethod
    def _build_class_block(
        cls, model: type[models.Model], fields: list[models.Field]
    ) -> list[str]:
        members = [cls._build_attribute(field) for field in fields]
        members += [
            f"+{trigger}()" for trigger, _ in DataModelIntrospector.get_triggers(model)
        ]
        if not members:
            return [f"    class {model.__name__}"]
        return (
            [f"    class {model.__name__} {{"]
            + [f"        {member}" for member in members]
            + ["    }"]
        )

    @staticmethod
    def _build_attribute(field: models.Field) -> str:
        timestamp_trigger = DataModelIntrospector.get_timestamp_trigger(field)
        suffix = f" {timestamp_trigger}" if timestamp_trigger else ""
        return f"+{field.get_internal_type()} {field.name}{suffix}"

    @staticmethod
    def _build_relation(model: type[models.Model], field: models.Field) -> str:
        target = field.related_model.__name__
        label = DataModelIntrospector.get_relation_label(field)
        if field.many_to_many:
            return f'{model.__name__} "*" --> "*" {target} : {label}'
        target_multiplicity = "0..1" if field.null else "1"
        source_multiplicity = "0..1" if field.one_to_one else "*"
        return f'{model.__name__} "{source_multiplicity}" --> "{target_multiplicity}" {target} : {label}'
