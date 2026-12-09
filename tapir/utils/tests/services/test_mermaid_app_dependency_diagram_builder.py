from collections import Counter

from django.apps import apps

from tapir.utils.services.mermaid_app_dependency_diagram_builder import (
    MermaidAppDependencyDiagramBuilder,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidAppDependencyDiagramBuilder(TapirUnitTest):
    def test_buildDiagram_default_countsTheRelationsBetweenAppsByKind(
        self,
    ):
        diagram = MermaidAppDependencyDiagramBuilder.build_diagram(
            [apps.get_app_config(label) for label in ["accounts", "log", "wirgarten"]]
        )

        self.assertTrue(diagram.startswith("flowchart LR\n    accounts\n    log\n"))
        self.assertIn('    log -->|"CASCADE 1, PROTECT 1"| accounts', diagram)
        self.assertIn('    wirgarten -->|"inherits 1"| accounts', diagram)

    def test_buildDiagram_targetAppNotGiven_ignoresTheRelation(self):
        diagram = MermaidAppDependencyDiagramBuilder.build_diagram(
            [apps.get_app_config("log")]
        )

        self.assertEqual('flowchart LR\n    log\n    click log href "log/"', diagram)

    def test_buildDiagram_default_linksEachAppToItsPage(self):
        diagram = MermaidAppDependencyDiagramBuilder.build_diagram(
            [apps.get_app_config("log")]
        )

        self.assertIn('    click log href "log/"', diagram)

    def test_formatRelationCounts_default_listsTheKindsSortedWithTheirCount(self):
        self.assertEqual(
            "CASCADE 2, PROTECT 1",
            MermaidAppDependencyDiagramBuilder.format_relation_counts(
                Counter({"PROTECT": 1, "CASCADE": 2})
            ),
        )
