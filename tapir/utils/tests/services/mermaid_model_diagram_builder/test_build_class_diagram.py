from tapir.utils.services.mermaid_model_diagram_builder import (
    MermaidModelDiagramBuilder,
)
from tapir.wirgarten.models import (
    Member,
    WaitingListEntry,
    QuestionaireTrafficSourceResponse,
    Subscription,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidModelDiagramBuilder(TapirUnitTest):
    def test_buildClassDiagram_default_listsTheFieldsAsAttributes(self):
        diagram = MermaidModelDiagramBuilder.build_class_diagram([Subscription])

        self.assertTrue(diagram.startswith("classDiagram\n    class Subscription {\n"))
        self.assertIn("        +ForeignKey member\n", diagram)
        self.assertIn("        +DateField start_date\n", diagram)

    def test_buildClassDiagram_multiTableInheritance_drawsInheritanceInsteadOfTheParentLink(
        self,
    ):
        diagram = MermaidModelDiagramBuilder.build_class_diagram([Member])

        self.assertIn("    TapirUser <|-- Member", diagram)
        self.assertNotIn("tapiruser_ptr", diagram)

    def test_buildClassDiagram_foreignKey_drawsAnAssociationWithMultiplicities(self):
        diagram = MermaidModelDiagramBuilder.build_class_diagram([Subscription])

        self.assertIn(
            '    Subscription "*" --> "1" Member : member DO_NOTHING', diagram
        )
        self.assertIn(
            '    Subscription "*" --> "0..1" GrowingPeriod : period DO_NOTHING', diagram
        )

    def test_buildClassDiagram_manyToMany_drawsAManyToManyAssociation(self):
        diagram = MermaidModelDiagramBuilder.build_class_diagram(
            [QuestionaireTrafficSourceResponse]
        )

        self.assertIn(
            '    QuestionaireTrafficSourceResponse "*" --> "*" QuestionaireTrafficSourceOption : sources',
            diagram,
        )

    def test_buildClassDiagram_modelHasTriggers_listsThemAsMethods(self):
        diagram = MermaidModelDiagramBuilder.build_class_diagram([WaitingListEntry])

        self.assertIn("        +post_save()\n", diagram)
        self.assertIn("        +post_delete()\n", diagram)

    def test_buildClassDiagram_automaticTimestamps_marksTheirTrigger(self):
        diagram = MermaidModelDiagramBuilder.build_class_diagram([Subscription])

        self.assertIn("        +DateTimeField created_at auto_now_add\n", diagram)
