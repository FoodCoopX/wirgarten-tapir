from django.apps import apps

from tapir.utils.services.mermaid_model_diagram_builder import (
    MermaidModelDiagramBuilder,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidModelDiagramBuilder(TapirUnitTest):
    def test_buildIndexPage_default_linksEachAppPageWithItsModels(self):
        page = MermaidModelDiagramBuilder.build_index_page(
            [apps.get_app_config("accounts")]
        )

        self.assertTrue(page.startswith("# Data model\n"))
        self.assertIn(
            "- [accounts](accounts.md): EmailChangeRequest, TapirUser, UpdateTapirUserLogEntry\n",
            page,
        )

    def test_buildIndexPage_default_containsTheOverviewDiagramsAndTriggers(self):
        page = MermaidModelDiagramBuilder.build_index_page(
            [apps.get_app_config(label) for label in ["accounts", "log"]]
        )

        self.assertIn("## References between apps\n", page)
        self.assertIn("```mermaid\nflowchart LR\n", page)
        self.assertIn("```mermaid\nerDiagram\n", page)
        self.assertIn("```mermaid\nclassDiagram\n", page)
        self.assertIn(
            "| log | LogEntry | save | `tapir.log.models.LogEntry.save` |", page
        )
        self.assertIn(
            "- `auto_now_add`: created_at (1 model), created_date (1 model)", page
        )
