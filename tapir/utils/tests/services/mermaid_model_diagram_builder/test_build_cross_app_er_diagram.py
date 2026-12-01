from django.apps import apps

from tapir.utils.services.mermaid_model_diagram_builder import (
    MermaidModelDiagramBuilder,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidModelDiagramBuilder(TapirUnitTest):
    def test_buildCrossAppErDiagram_default_containsOnlyRelationsBetweenApps(self):
        diagram = MermaidModelDiagramBuilder.build_cross_app_er_diagram(
            [apps.get_app_config(label) for label in ["accounts", "log"]]
        )

        self.assertIn('    TapirUser |o--o{ LogEntry : "user PROTECT"', diagram)
        self.assertIn('    TapirUser |o--o{ LogEntry : "actor CASCADE"', diagram)
        self.assertNotIn("EmailChangeRequest", diagram)
