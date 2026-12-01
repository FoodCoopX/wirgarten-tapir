from django.apps import apps

from tapir.utils.services.mermaid_model_diagram_builder import (
    MermaidModelDiagramBuilder,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidModelDiagramBuilder(TapirUnitTest):
    def test_buildAppOverviewDiagram_default_countsTheRelationsBetweenAppsByKind(
        self,
    ):
        diagram = MermaidModelDiagramBuilder.build_app_overview_diagram(
            [apps.get_app_config(label) for label in ["accounts", "log", "wirgarten"]]
        )

        self.assertTrue(diagram.startswith("flowchart LR\n    accounts\n    log\n"))
        self.assertIn('    log -->|"CASCADE 1, PROTECT 1"| accounts', diagram)
        self.assertIn('    wirgarten -->|"inherits 1"| accounts', diagram)

    def test_buildAppOverviewDiagram_targetAppNotGiven_ignoresTheRelation(self):
        diagram = MermaidModelDiagramBuilder.build_app_overview_diagram(
            [apps.get_app_config("log")]
        )

        self.assertEqual("flowchart LR\n    log", diagram)
