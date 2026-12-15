from django.apps import apps

from tapir.utils.services.mermaid_class_diagram_builder import (
    MermaidClassDiagramBuilder,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


def get_no_url(model):
    return None


class TestMermaidClassDiagramBuilder(TapirUnitTest):
    def test_buildCrossAppDiagram_default_groupsTheModelsByAppWithTheirTriggers(
        self,
    ):
        diagram = MermaidClassDiagramBuilder.build_cross_app_diagram(
            [apps.get_app_config(label) for label in ["accounts", "log"]], get_no_url
        )

        self.assertIn("    namespace accounts {\n        class TapirUser\n", diagram)
        self.assertIn(
            "    namespace log {\n        class LogEntry {\n            +save()\n        }\n    }",
            diagram,
        )
        self.assertIn("    LogEntry <|-- UpdateTapirUserLogEntry", diagram)
        self.assertIn('    LogEntry "*" --> "0..1" TapirUser : user PROTECT', diagram)
        self.assertNotIn("EmailChangeRequest", diagram)

    def test_buildCrossAppDiagram_modelsHaveUrls_linksEachDrawnClass(self):
        diagram = MermaidClassDiagramBuilder.build_cross_app_diagram(
            [apps.get_app_config(label) for label in ["accounts", "log"]],
            lambda model: f"{model._meta.app_label}/#{model.__name__.lower()}",
        )

        self.assertIn('    click TapirUser href "accounts/#tapiruser"', diagram)
        self.assertIn('    click LogEntry href "log/#logentry"', diagram)
