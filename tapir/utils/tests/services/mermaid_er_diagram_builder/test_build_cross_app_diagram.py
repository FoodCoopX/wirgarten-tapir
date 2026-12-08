from django.apps import apps

from tapir.utils.services.mermaid_er_diagram_builder import MermaidErDiagramBuilder
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidErDiagramBuilder(TapirUnitTest):
    def test_buildCrossAppDiagram_default_containsOnlyRelationsBetweenApps(self):
        diagram = MermaidErDiagramBuilder.build_cross_app_diagram(
            [apps.get_app_config(label) for label in ["accounts", "log"]]
        )

        self.assertIn('    TapirUser |o--o{ LogEntry : "user PROTECT"', diagram)
        self.assertIn('    TapirUser |o--o{ LogEntry : "actor CASCADE"', diagram)
        self.assertNotIn("EmailChangeRequest", diagram)
