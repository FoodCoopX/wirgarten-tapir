from tapir.utils.services.mermaid_model_diagram_builder import (
    MermaidModelDiagramBuilder,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidModelDiagramBuilder(TapirUnitTest):
    def test_getAppConfigs_noAppLabels_returnsTheTapirAppsWithModelsSortedByLabel(
        self,
    ):
        labels = [
            app_config.label
            for app_config in MermaidModelDiagramBuilder.get_app_configs([])
        ]

        self.assertIn("wirgarten", labels)
        self.assertIn("accounts", labels)
        self.assertNotIn("products", labels)
        self.assertNotIn("auth", labels)
        self.assertEqual(sorted(labels), labels)

    def test_getAppConfigs_appLabelsGiven_returnsTheseAppsInTheGivenOrder(self):
        labels = [
            app_config.label
            for app_config in MermaidModelDiagramBuilder.get_app_configs(
                ["wirgarten", "accounts"]
            )
        ]

        self.assertEqual(["wirgarten", "accounts"], labels)
