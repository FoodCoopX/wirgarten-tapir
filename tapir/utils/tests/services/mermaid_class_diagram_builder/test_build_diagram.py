from tapir.utils.services.mermaid_class_diagram_builder import (
    MermaidClassDiagramBuilder,
)
from tapir.wirgarten.models import (
    Member,
    WaitingListEntry,
    QuestionaireTrafficSourceResponse,
    Subscription,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


def get_no_url(model):
    return None


class TestMermaidClassDiagramBuilder(TapirUnitTest):
    def test_buildDiagram_default_listsTheFieldsAsAttributes(self):
        diagram = MermaidClassDiagramBuilder.build_diagram([Subscription], get_no_url)

        self.assertTrue(diagram.startswith("classDiagram\n    class Subscription {\n"))
        self.assertIn("        +ForeignKey member\n", diagram)
        self.assertIn("        +DateField start_date\n", diagram)

    def test_buildDiagram_multiTableInheritance_drawsInheritanceInsteadOfTheParentLink(
        self,
    ):
        diagram = MermaidClassDiagramBuilder.build_diagram([Member], get_no_url)

        self.assertIn("    TapirUser <|-- Member", diagram)
        self.assertNotIn("tapiruser_ptr", diagram)

    def test_buildDiagram_foreignKey_drawsAnAssociationWithMultiplicities(self):
        diagram = MermaidClassDiagramBuilder.build_diagram([Subscription], get_no_url)

        self.assertIn(
            '    Subscription "*" --> "1" Member : member DO_NOTHING', diagram
        )
        self.assertIn(
            '    Subscription "*" --> "0..1" GrowingPeriod : period DO_NOTHING', diagram
        )

    def test_buildDiagram_manyToMany_drawsAManyToManyAssociation(self):
        diagram = MermaidClassDiagramBuilder.build_diagram(
            [QuestionaireTrafficSourceResponse], get_no_url
        )

        self.assertIn(
            '    QuestionaireTrafficSourceResponse "*" --> "*" QuestionaireTrafficSourceOption : sources',
            diagram,
        )

    def test_buildDiagram_modelHasTriggers_listsThemAsMethods(self):
        diagram = MermaidClassDiagramBuilder.build_diagram(
            [WaitingListEntry], get_no_url
        )

        self.assertIn("        +post_save()\n", diagram)
        self.assertIn("        +post_delete()\n", diagram)

    def test_buildDiagram_automaticTimestamps_marksTheirTrigger(self):
        diagram = MermaidClassDiagramBuilder.build_diagram([Subscription], get_no_url)

        self.assertIn("        +DateTimeField created_at auto_now_add\n", diagram)

    def test_buildDiagram_modelsHaveUrls_linksTheClassesThatHaveOne(self):
        diagram = MermaidClassDiagramBuilder.build_diagram(
            [Subscription],
            lambda model: "#subscription" if model is Subscription else None,
        )

        self.assertIn('    click Subscription href "#subscription"', diagram)
        self.assertNotIn("click Member", diagram)

    def test_buildDiagram_relatedModelHasUrl_linksTheRelatedClassToo(self):
        diagram = MermaidClassDiagramBuilder.build_diagram(
            [Subscription], lambda model: f"#{model.__name__.lower()}"
        )

        self.assertIn('    click Member href "#member"', diagram)
