from collections import Counter

from django.apps import AppConfig

from tapir.utils.services.data_model_introspector import DataModelIntrospector


class MermaidAppDependencyDiagramBuilder:
    """Draws which app references which, counting the relations by on_delete behaviour."""

    @staticmethod
    def build_diagram(app_configs: list[AppConfig]) -> str:
        relation_counts: dict[tuple[str, str], Counter] = {}
        for model, field in DataModelIntrospector.get_cross_app_relations(app_configs):
            app_pair = (model._meta.app_label, field.related_model._meta.app_label)
            relation_counts.setdefault(app_pair, Counter())[
                DataModelIntrospector.get_relation_kind(field)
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
