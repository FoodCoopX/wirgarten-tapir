from pathlib import Path

from django.core.management import BaseCommand

from tapir.utils.services.data_model_introspector import DataModelIntrospector
from tapir.utils.services.data_model_page_builder import DataModelPageBuilder


class Command(BaseCommand):
    help = (
        "Writes the data model as Mermaid diagrams (entity relationship and class "
        "diagram), one Markdown page per app."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "app_labels",
            nargs="*",
            help="Apps to describe. Default: all Tapir apps that have models.",
        )
        parser.add_argument(
            "--output-dir",
            default="docs/dev/data_model",
            help="Directory for the Markdown pages. Default: docs/dev/data_model",
        )

    def handle(self, *args, **options):
        app_configs = DataModelIntrospector.get_app_configs(options["app_labels"])
        output_dir = Path(options["output_dir"])
        output_dir.mkdir(parents=True, exist_ok=True)

        for app_config in app_configs:
            (output_dir / f"{app_config.label}.md").write_text(
                DataModelPageBuilder.build_app_page(app_config, app_configs)
            )
        if not options["app_labels"]:
            (output_dir / "README.md").write_text(
                DataModelPageBuilder.build_index_page(app_configs)
            )

        self.stdout.write(f"Wrote {len(app_configs)} pages to {output_dir}")
