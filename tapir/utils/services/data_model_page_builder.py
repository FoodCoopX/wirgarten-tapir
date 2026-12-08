from django.apps import AppConfig
from django.template.loader import render_to_string

from tapir.utils.services.data_model_introspector import DataModelIntrospector
from tapir.utils.services.mermaid_app_dependency_diagram_builder import (
    MermaidAppDependencyDiagramBuilder,
)
from tapir.utils.services.mermaid_class_diagram_builder import (
    MermaidClassDiagramBuilder,
)
from tapir.utils.services.mermaid_er_diagram_builder import MermaidErDiagramBuilder


class DataModelPageBuilder:
    """Renders the data model as Markdown pages with Mermaid diagrams, which GitHub renders.

    The index page gives the overview: which app references which, the models that are
    referenced across apps, and the triggers that run code when an object is saved or
    deleted. Each app gets its own page with all its fields. Relations are labelled with
    their on_delete behaviour, which matters for deleting data.
    """

    @staticmethod
    def build_app_page(app_config: AppConfig) -> str:
        app_models = DataModelIntrospector.get_sorted_models(app_config)
        return render_to_string(
            "utils/data_model/app_page.md",
            {
                "app_label": app_config.label,
                "er_diagram": MermaidErDiagramBuilder.build_diagram(app_models),
                "class_diagram": MermaidClassDiagramBuilder.build_diagram(app_models),
            },
        )

    @classmethod
    def build_index_page(cls, app_configs: list[AppConfig]) -> str:
        return render_to_string(
            "utils/data_model/index_page.md",
            {
                "app_dependency_diagram": MermaidAppDependencyDiagramBuilder.build_diagram(
                    app_configs
                ),
                "cross_app_er_diagram": MermaidErDiagramBuilder.build_cross_app_diagram(
                    app_configs
                ),
                "cross_app_class_diagram": MermaidClassDiagramBuilder.build_cross_app_diagram(
                    app_configs
                ),
                "triggers": cls._get_trigger_rows(app_configs),
                "timestamps": cls._get_timestamp_rows(app_configs),
                "app_pages": cls._get_app_page_rows(app_configs),
            },
        )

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
