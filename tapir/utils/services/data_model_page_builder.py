from django.apps import AppConfig
from django.db import models
from django.template.loader import render_to_string

from tapir.utils.services.data_model_docs_url_builder import DataModelDocsUrlBuilder
from tapir.utils.services.data_model_introspector import DataModelIntrospector
from tapir.utils.services.mermaid_app_dependency_diagram_builder import (
    MermaidAppDependencyDiagramBuilder,
)
from tapir.utils.services.mermaid_class_diagram_builder import (
    MermaidClassDiagramBuilder,
)
from tapir.utils.services.mermaid_er_diagram_builder import MermaidErDiagramBuilder


class DataModelPageBuilder:
    """Renders the data model as linked Markdown pages with Mermaid diagrams.

    The index page gives the overview: which app references which, the models that are
    referenced across apps, and the triggers that run code when an object is saved or
    deleted. Each app gets its own page with its diagrams and one section per model that
    links the models it references and the models that reference it, so a developer can
    follow relations from page to page. Relations are labelled with their on_delete
    behaviour, which matters for deleting data.
    """

    @classmethod
    def build_app_page(
        cls, app_config: AppConfig, documented_app_configs: list[AppConfig]
    ) -> str:
        """documented_app_configs: the apps that get a page, links point only to them."""
        documented_app_labels = {
            documented.label for documented in documented_app_configs
        }
        app_models = DataModelIntrospector.get_sorted_models(app_config)
        relation_counts = DataModelIntrospector.count_cross_app_relations(
            documented_app_configs
        )
        return cls._render(
            "utils/data_model/app_page.md",
            {
                "app_label": app_config.label,
                "references_to": [
                    {
                        "app_label": target,
                        "relations": MermaidAppDependencyDiagramBuilder.format_relation_counts(
                            counter
                        ),
                    }
                    for (source, target), counter in sorted(relation_counts.items())
                    if source == app_config.label
                ],
                "referenced_by": [
                    {
                        "app_label": source,
                        "relations": MermaidAppDependencyDiagramBuilder.format_relation_counts(
                            counter
                        ),
                    }
                    for (source, target), counter in sorted(relation_counts.items())
                    if target == app_config.label
                ],
                "er_diagram": MermaidErDiagramBuilder.build_diagram(app_models),
                "class_diagram": MermaidClassDiagramBuilder.build_diagram(
                    app_models,
                    lambda model: DataModelDocsUrlBuilder.build_model_url(
                        model, app_config.label, documented_app_labels
                    ),
                ),
                "models": [
                    cls._get_model_section(model, documented_app_labels)
                    for model in app_models
                ],
            },
        )

    @classmethod
    def build_index_page(cls, app_configs: list[AppConfig]) -> str:
        documented_app_labels = {app_config.label for app_config in app_configs}
        return cls._render(
            "utils/data_model/index_page.md",
            {
                "app_dependency_diagram": MermaidAppDependencyDiagramBuilder.build_diagram(
                    app_configs
                ),
                "cross_app_er_diagram": MermaidErDiagramBuilder.build_cross_app_diagram(
                    app_configs
                ),
                "cross_app_class_diagram": MermaidClassDiagramBuilder.build_cross_app_diagram(
                    app_configs,
                    lambda model: DataModelDocsUrlBuilder.build_model_url(
                        model, None, documented_app_labels
                    ),
                ),
                "triggers": cls._get_trigger_rows(app_configs),
                "timestamps": cls._get_timestamp_rows(app_configs),
                "app_pages": cls._get_app_page_rows(app_configs),
            },
        )

    @staticmethod
    def _render(template_name: str, context: dict) -> str:
        # Template tags leave blank lines behind, the page ends with exactly one newline
        return render_to_string(template_name, context).strip() + "\n"

    @classmethod
    def _get_model_section(
        cls, model: type[models.Model], documented_app_labels: set[str]
    ) -> dict:
        return {
            "name": model.__name__,
            "outgoing": [
                {
                    "field_name": field.name,
                    "target": cls._build_model_link(
                        field.related_model, model, documented_app_labels
                    ),
                    "kind": DataModelIntrospector.get_relation_kind(field),
                }
                for field in DataModelIntrospector.get_relations(model)
            ],
            "incoming": [
                {
                    "source": cls._build_model_link(
                        source_model, model, documented_app_labels
                    ),
                    "field_name": field.name,
                    "kind": DataModelIntrospector.get_relation_kind(field),
                }
                for source_model, field in DataModelIntrospector.get_incoming_relations(
                    model
                )
            ],
        }

    @staticmethod
    def _build_model_link(
        model: type[models.Model],
        current_model: type[models.Model],
        documented_app_labels: set[str],
    ) -> str:
        """Links a model to its section: on the same page, on the page of its app, or not
        at all if its app has no page."""
        app_label = model._meta.app_label
        anchor = model.__name__.lower()
        if app_label == current_model._meta.app_label:
            return f"[{model.__name__}](#{anchor})"
        if app_label in documented_app_labels:
            return f"[{app_label}.{model.__name__}]({app_label}.md#{anchor})"
        return f"{app_label}.{model.__name__}"

    @staticmethod
    def _get_trigger_rows(app_configs: list[AppConfig]) -> list[dict]:
        return [
            {
                "app_label": app_config.label,
                "model_name": model.__name__,
                "trigger": trigger,
                "handler": handler,
            }
            for app_config in app_configs
            for model in DataModelIntrospector.get_sorted_models(app_config)
            for trigger, handler in DataModelIntrospector.get_triggers(model)
        ]

    @staticmethod
    def _get_timestamp_rows(app_configs: list[AppConfig]) -> list[dict]:
        counts = DataModelIntrospector.count_timestamp_fields(app_configs)
        return [
            {
                "trigger": timestamp_trigger,
                "field_names": ", ".join(
                    f"{field_name} ({count} {'model' if count == 1 else 'models'})"
                    for field_name, count in sorted(counter.items())
                ),
            }
            for timestamp_trigger, counter in sorted(counts.items())
        ]

    @staticmethod
    def _get_app_page_rows(app_configs: list[AppConfig]) -> list[dict]:
        return [
            {
                "app_label": app_config.label,
                "model_names": ", ".join(
                    model.__name__
                    for model in DataModelIntrospector.get_sorted_models(app_config)
                ),
            }
            for app_config in app_configs
        ]
