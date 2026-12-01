from collections import Counter

from django.apps import AppConfig, apps
from django.db import models
from django.db.models import signals

GENERATED_NOTICE = (
    "Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand."
)

# Model signals that run code when an object is saved or deleted
TRACKED_SIGNALS = {
    "pre_save": signals.pre_save,
    "post_save": signals.post_save,
    "pre_delete": signals.pre_delete,
    "post_delete": signals.post_delete,
}
TRACKED_METHOD_OVERRIDES = ["save", "delete"]


class MermaidModelDiagramBuilder:
    """Describes the Django models as Mermaid diagrams, which GitHub renders in Markdown files.

    The index page gives the overview: which app references which, the models that are
    referenced across apps, and the triggers (signal receivers and overridden save/delete)
    that run code when an object is saved or deleted. Each app gets its own page with all
    its fields. Relations are labelled with their on_delete behaviour, which matters for
    deleting data.
    """

    @staticmethod
    def get_app_configs(app_labels: list[str]) -> list[AppConfig]:
        if app_labels:
            return [apps.get_app_config(app_label) for app_label in app_labels]
        return sorted(
            [
                app_config
                for app_config in apps.get_app_configs()
                if app_config.name.startswith("tapir.")
                and len(list(app_config.get_models())) > 0
            ],
            key=lambda app_config: app_config.label,
        )

    @staticmethod
    def get_triggers(model: type[models.Model]) -> list[tuple[str, str]]:
        """Returns (trigger, handler) pairs: signal receivers registered for this model and
        save/delete methods that the model class itself overrides."""
        triggers = []
        for signal_name, signal in TRACKED_SIGNALS.items():
            # Django returns the sync and the async receivers separately
            sync_receivers, async_receivers = signal._live_receivers(model)
            for receiver in sync_receivers + async_receivers:
                triggers.append(
                    (signal_name, f"{receiver.__module__}.{receiver.__qualname__}")
                )
        for method_name in TRACKED_METHOD_OVERRIDES:
            if method_name in model.__dict__:
                triggers.append(
                    (method_name, f"{model.__module__}.{model.__name__}.{method_name}")
                )
        return triggers

    @classmethod
    def build_app_page(cls, app_config: AppConfig) -> str:
        app_models = cls._get_sorted_models(app_config)
        return "\n".join(
            [
                f"# {app_config.label}",
                "",
                GENERATED_NOTICE,
                "",
                "## Entity relationship diagram",
                "",
                "```mermaid",
                cls.build_er_diagram(app_models),
                "```",
                "",
                "## Class diagram",
                "",
                "```mermaid",
                cls.build_class_diagram(app_models),
                "```",
                "",
            ]
        )

    @classmethod
    def build_index_page(cls, app_configs: list[AppConfig]) -> str:
        lines = [
            "# Data model",
            "",
            GENERATED_NOTICE,
            "",
            "## References between apps",
            "",
            "Each arrow counts the relations from the models of one app to the models of "
            "another, by on_delete behaviour. `inherits` is multi-table inheritance.",
            "",
            "```mermaid",
            cls.build_app_overview_diagram(app_configs),
            "```",
            "",
            "## Entity relationships across apps",
            "",
            "Only the models and relations that cross an app boundary.",
            "",
            "```mermaid",
            cls.build_cross_app_er_diagram(app_configs),
            "```",
            "",
            "## Classes across apps",
            "",
            "The same models as UML classes, grouped by app. Methods are triggers, see "
            "below.",
            "",
            "```mermaid",
            cls.build_cross_app_class_diagram(app_configs),
            "```",
            "",
            "## Triggers",
            "",
            "Code that runs when an object is saved or deleted: signal receivers and "
            "overridden `save()`/`delete()` methods. Subclasses inherit overridden methods.",
            "",
            "| App | Model | Trigger | Handler |",
            "|---|---|---|---|",
        ]
        for app_config in app_configs:
            for model in cls._get_sorted_models(app_config):
                for trigger, handler in cls.get_triggers(model):
                    lines.append(
                        f"| {app_config.label} | {model.__name__} | {trigger} | `{handler}` |"
                    )
        lines.extend(["", "Timestamps that Django sets automatically:", ""])
        for timestamp_trigger, field_names in cls._get_timestamp_summary(
            app_configs
        ).items():
            lines.append(f"- `{timestamp_trigger}`: {field_names}")
        lines.extend(
            [
                "",
                "## Pages per app",
                "",
                "All fields of each model; relations to models of other apps are drawn too.",
                "",
            ]
        )
        for app_config in app_configs:
            model_names = ", ".join(
                model.__name__ for model in cls._get_sorted_models(app_config)
            )
            lines.append(
                f"- [{app_config.label}]({app_config.label}.md): {model_names}"
            )
        lines.append("")
        return "\n".join(lines)

    @classmethod
    def build_app_overview_diagram(cls, app_configs: list[AppConfig]) -> str:
        relation_counts: dict[tuple[str, str], Counter] = {}
        for model, field in cls._get_cross_app_relations(app_configs):
            app_pair = (model._meta.app_label, field.related_model._meta.app_label)
            relation_counts.setdefault(app_pair, Counter())[
                cls._get_relation_kind(field)
            ] += 1

        lines = ["flowchart LR"]
        for app_config in app_configs:
            lines.append(f"    {app_config.label}")
        for (source, target), counter in sorted(relation_counts.items()):
            label = ", ".join(
                f"{kind} {count}" for kind, count in sorted(counter.items())
            )
            lines.append(f'    {source} -->|"{label}"| {target}')
        return "\n".join(lines)

    @classmethod
    def build_cross_app_er_diagram(cls, app_configs: list[AppConfig]) -> str:
        lines = ["erDiagram"]
        for model, field in cls._get_cross_app_relations(app_configs):
            lines.append(f"    {cls._build_er_relation(model, field)}")
        return "\n".join(lines)

    @classmethod
    def build_cross_app_class_diagram(cls, app_configs: list[AppConfig]) -> str:
        cross_app_relations = cls._get_cross_app_relations(app_configs)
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
            if cls._is_parent_link(field):
                lines.append(
                    f"    {field.related_model.__name__} <|-- {model.__name__}"
                )
            else:
                lines.append(f"    {cls._build_class_relation(model, field)}")
        return "\n".join(lines)

    @classmethod
    def build_er_diagram(cls, app_models: list[type[models.Model]]) -> str:
        lines = ["erDiagram"]
        for model in app_models:
            lines.append(f"    {model.__name__} {{")
            for field in model._meta.local_fields:
                lines.append(f"        {cls._build_er_attribute(field)}")
            for field in model._meta.local_many_to_many:
                lines.append(f"        {field.get_internal_type()} {field.name}")
            lines.append("    }")
        for model in app_models:
            for field in cls._get_relations(model):
                lines.append(f"    {cls._build_er_relation(model, field)}")
        return "\n".join(lines)

    @classmethod
    def build_class_diagram(cls, app_models: list[type[models.Model]]) -> str:
        lines = ["classDiagram"]
        for model in app_models:
            fields = [
                field
                for field in model._meta.local_fields + model._meta.local_many_to_many
                if not cls._is_parent_link(field)
            ]
            lines.extend(cls._build_class_block(model, fields=fields))
        for model in app_models:
            for parent in model._meta.parents:
                lines.append(f"    {parent.__name__} <|-- {model.__name__}")
            for field in cls._get_relations(model):
                if not cls._is_parent_link(field):
                    lines.append(f"    {cls._build_class_relation(model, field)}")
        return "\n".join(lines)

    @classmethod
    def _build_class_block(
        cls, model: type[models.Model], fields: list[models.Field]
    ) -> list[str]:
        members = [cls._build_class_attribute(field) for field in fields]
        members += [f"+{trigger}()" for trigger, _ in cls.get_triggers(model)]
        if not members:
            return [f"    class {model.__name__}"]
        return (
            [f"    class {model.__name__} {{"]
            + [f"        {member}" for member in members]
            + ["    }"]
        )

    @classmethod
    def _build_class_attribute(cls, field: models.Field) -> str:
        timestamp_trigger = cls._get_timestamp_trigger(field)
        suffix = f" {timestamp_trigger}" if timestamp_trigger else ""
        return f"+{field.get_internal_type()} {field.name}{suffix}"

    @classmethod
    def _get_cross_app_relations(
        cls, app_configs: list[AppConfig]
    ) -> list[tuple[type[models.Model], models.Field]]:
        app_labels = {app_config.label for app_config in app_configs}
        relations = []
        for app_config in app_configs:
            for model in cls._get_sorted_models(app_config):
                for field in cls._get_relations(model):
                    target_app_label = field.related_model._meta.app_label
                    if target_app_label != app_config.label and (
                        target_app_label in app_labels
                    ):
                        relations.append((model, field))
        return relations

    @classmethod
    def _get_timestamp_summary(cls, app_configs: list[AppConfig]) -> dict[str, str]:
        counts: dict[str, Counter] = {}
        for app_config in app_configs:
            for model in cls._get_sorted_models(app_config):
                for field in model._meta.local_fields:
                    timestamp_trigger = cls._get_timestamp_trigger(field)
                    if timestamp_trigger:
                        counts.setdefault(timestamp_trigger, Counter())[field.name] += 1
        return {
            timestamp_trigger: ", ".join(
                f"{field_name} ({count} {'model' if count == 1 else 'models'})"
                for field_name, count in sorted(counter.items())
            )
            for timestamp_trigger, counter in sorted(counts.items())
        }

    @staticmethod
    def _get_timestamp_trigger(field: models.Field) -> str | None:
        # auto_now_add: set when the object is created, auto_now: set on every save
        if getattr(field, "auto_now_add", False):
            return "auto_now_add"
        if getattr(field, "auto_now", False):
            return "auto_now"
        return None

    @staticmethod
    def _get_relations(model: type[models.Model]) -> list[models.Field]:
        return [
            field
            for field in model._meta.local_fields + model._meta.local_many_to_many
            if field.is_relation
        ]

    @staticmethod
    def _get_sorted_models(app_config: AppConfig) -> list[type[models.Model]]:
        return sorted(app_config.get_models(), key=lambda model: model.__name__)

    @staticmethod
    def _is_parent_link(field: models.Field) -> bool:
        return getattr(field.remote_field, "parent_link", False)

    @classmethod
    def _get_relation_kind(cls, field: models.Field) -> str:
        if cls._is_parent_link(field):
            return "inherits"
        if field.many_to_many:
            return "M2M"
        return field.remote_field.on_delete.__name__

    @classmethod
    def _build_er_attribute(cls, field: models.Field) -> str:
        if field.primary_key:
            key = " PK"
        elif field.is_relation:
            key = " FK"
        elif field.unique:
            key = " UK"
        else:
            key = ""
        timestamp_trigger = cls._get_timestamp_trigger(field)
        comment = f' "{timestamp_trigger}"' if timestamp_trigger else ""
        return f"{field.get_internal_type()} {field.name}{key}{comment}"

    @classmethod
    def _build_er_relation(cls, model: type[models.Model], field: models.Field) -> str:
        target = field.related_model.__name__
        label = cls._build_relation_label(field)
        if field.many_to_many:
            return f'{model.__name__} }}o--o{{ {target} : "{label}"'
        target_cardinality = "|o" if field.null else "||"
        source_cardinality = "o|" if field.one_to_one else "o{"
        return f'{target} {target_cardinality}--{source_cardinality} {model.__name__} : "{label}"'

    @classmethod
    def _build_class_relation(
        cls, model: type[models.Model], field: models.Field
    ) -> str:
        target = field.related_model.__name__
        label = cls._build_relation_label(field)
        if field.many_to_many:
            return f'{model.__name__} "*" --> "*" {target} : {label}'
        target_multiplicity = "0..1" if field.null else "1"
        source_multiplicity = "0..1" if field.one_to_one else "*"
        return f'{model.__name__} "{source_multiplicity}" --> "{target_multiplicity}" {target} : {label}'

    @staticmethod
    def _build_relation_label(field: models.Field) -> str:
        if field.many_to_many:
            return field.name
        return f"{field.name} {field.remote_field.on_delete.__name__}"
