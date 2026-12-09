from collections import Counter

from django.apps import AppConfig

from tapir.utils.services.data_model_docs_url_builder import DataModelDocsUrlBuilder
from tapir.utils.services.data_model_introspector import DataModelIntrospector


class MermaidAppDependencyDiagramBuilder:
    """Draws which app references which, counting the relations by on_delete behaviour.
    Each app links to its page, the diagram is meant for the index page."""

    @classmethod
    def build_diagram(cls, app_configs: list[AppConfig]) -> str:
        lines = ["flowchart LR"]
        for app_config in app_configs:
            lines.append(f"    {app_config.label}")
        for (source, target), counter in sorted(
            DataModelIntrospector.count_cross_app_relations(app_configs).items()
        ):
            lines.append(
                f'    {source} -->|"{cls.format_relation_counts(counter)}"| {target}'
            )
        for app_config in app_configs:
            url = DataModelDocsUrlBuilder.build_app_url(
                app_config.label, from_app_page=False
            )
            lines.append(f'    click {app_config.label} href "{url}"')
        return "\n".join(lines)

    @staticmethod
    def format_relation_counts(counter: Counter) -> str:
        return ", ".join(f"{kind} {count}" for kind, count in sorted(counter.items()))
