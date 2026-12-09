from collections import Counter

from django.apps import AppConfig

from tapir.utils.services.data_model_introspector import DataModelIntrospector


class MermaidAppDependencyDiagramBuilder:
    """Draws which app references which, counting the relations by on_delete behaviour."""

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
        return "\n".join(lines)

    @staticmethod
    def format_relation_counts(counter: Counter) -> str:
        return ", ".join(f"{kind} {count}" for kind, count in sorted(counter.items()))
