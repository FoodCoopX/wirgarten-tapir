from tapir.log.models import LogEntry
from tapir.utils.services.mermaid_model_diagram_builder import (
    MermaidModelDiagramBuilder,
)
from tapir.wirgarten.models import MandateReference, WaitingListEntry
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidModelDiagramBuilder(TapirUnitTest):
    def test_getTriggers_modelHasSignalReceivers_returnsThemWithTheirHandlers(self):
        triggers = MermaidModelDiagramBuilder.get_triggers(WaitingListEntry)

        self.assertIn(
            ("post_save", "tapir.wirgarten.tapirmail.create_or_update_recipient"),
            triggers,
        )
        self.assertIn(
            ("post_delete", "tapir.wirgarten.tapirmail.delete_recipient"), triggers
        )

    def test_getTriggers_modelOverridesSave_returnsTheOverride(self):
        triggers = MermaidModelDiagramBuilder.get_triggers(LogEntry)

        self.assertEqual([("save", "tapir.log.models.LogEntry.save")], triggers)

    def test_getTriggers_modelWithoutTriggers_returnsEmptyList(self):
        self.assertEqual([], MermaidModelDiagramBuilder.get_triggers(MandateReference))
