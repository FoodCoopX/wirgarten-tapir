from django.apps import apps

from tapir.utils.services.mermaid_model_diagram_builder import (
    MermaidModelDiagramBuilder,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidModelDiagramBuilder(TapirUnitTest):
    def test_buildAppPage_default_containsBothDiagramsOfTheApp(self):
        page = MermaidModelDiagramBuilder.build_app_page(
            apps.get_app_config("accounts")
        )

        self.assertTrue(page.startswith("# accounts\n"))
        self.assertIn("## Entity relationship diagram\n\n```mermaid\nerDiagram\n", page)
        self.assertIn("## Class diagram\n\n```mermaid\nclassDiagram\n", page)
        self.assertIn("    class TapirUser {", page)
