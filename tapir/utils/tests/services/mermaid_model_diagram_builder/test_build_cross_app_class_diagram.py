from django.apps import apps

from tapir.utils.services.mermaid_model_diagram_builder import (
    MermaidModelDiagramBuilder,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidModelDiagramBuilder(TapirUnitTest):
    def test_buildCrossAppClassDiagram_default_groupsTheModelsByAppWithTheirTriggers(
        self,
    ):
        diagram = MermaidModelDiagramBuilder.build_cross_app_class_diagram(
            [apps.get_app_config(label) for label in ["accounts", "log"]]
        )

        self.assertIn("    namespace accounts {\n        class TapirUser\n", diagram)
        self.assertIn(
            "    namespace log {\n        class LogEntry {\n            +save()\n        }\n    }",
            diagram,
        )
        self.assertIn("    LogEntry <|-- UpdateTapirUserLogEntry", diagram)
        self.assertIn('    LogEntry "*" --> "0..1" TapirUser : user PROTECT', diagram)
        self.assertNotIn("EmailChangeRequest", diagram)
