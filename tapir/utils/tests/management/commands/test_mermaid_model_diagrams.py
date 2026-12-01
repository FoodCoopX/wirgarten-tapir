import tempfile
from pathlib import Path

from django.core.management import call_command

from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidModelDiagramsCommand(TapirUnitTest):
    def test_mermaidModelDiagrams_noAppLabels_writesOnePagePerAppAndTheIndex(self):
        with tempfile.TemporaryDirectory() as output_dir:
            call_command("mermaid_model_diagrams", output_dir=output_dir)

            written = {path.name for path in Path(output_dir).iterdir()}

        self.assertIn("README.md", written)
        self.assertIn("wirgarten.md", written)
        self.assertIn("accounts.md", written)

    def test_mermaidModelDiagrams_appLabelsGiven_writesOnlyThesePagesWithoutIndex(
        self,
    ):
        with tempfile.TemporaryDirectory() as output_dir:
            call_command("mermaid_model_diagrams", "accounts", output_dir=output_dir)

            written = {path.name for path in Path(output_dir).iterdir()}

        self.assertEqual({"accounts.md"}, written)
