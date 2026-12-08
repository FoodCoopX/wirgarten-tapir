from tapir.utils.services.mermaid_er_diagram_builder import MermaidErDiagramBuilder
from tapir.wirgarten.models import (
    MandateReference,
    Member,
    QuestionaireTrafficSourceResponse,
    Subscription,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestMermaidErDiagramBuilder(TapirUnitTest):
    def test_buildDiagram_default_listsTheFieldsWithTheirKeys(self):
        diagram = MermaidErDiagramBuilder.build_diagram([MandateReference])

        self.assertTrue(diagram.startswith("erDiagram\n    MandateReference {\n"))
        self.assertIn("        CharField ref PK\n", diagram)
        self.assertIn("        ForeignKey member FK\n", diagram)
        self.assertIn("        DateTimeField start_ts\n", diagram)

    def test_buildDiagram_automaticTimestamps_commentsTheirTrigger(self):
        diagram = MermaidErDiagramBuilder.build_diagram([Subscription])

        self.assertIn('        DateTimeField created_at "auto_now_add"\n', diagram)
        self.assertIn('        DateTimeField updated_at "auto_now"\n', diagram)

    def test_buildDiagram_uniqueField_marksItAsUniqueKey(self):
        diagram = MermaidErDiagramBuilder.build_diagram([Member])

        self.assertIn("        IntegerField member_no UK\n", diagram)

    def test_buildDiagram_foreignKey_drawsTheRelationWithItsOnDelete(self):
        diagram = MermaidErDiagramBuilder.build_diagram([Subscription])

        self.assertIn('    Member ||--o{ Subscription : "member DO_NOTHING"', diagram)

    def test_buildDiagram_nullableForeignKey_drawsAnOptionalRelation(self):
        diagram = MermaidErDiagramBuilder.build_diagram([Subscription])

        self.assertIn(
            '    GrowingPeriod |o--o{ Subscription : "period DO_NOTHING"', diagram
        )

    def test_buildDiagram_multiTableInheritance_drawsTheParentLinkAsOneToOne(self):
        diagram = MermaidErDiagramBuilder.build_diagram([Member])

        self.assertIn('    TapirUser ||--o| Member : "tapiruser_ptr CASCADE"', diagram)

    def test_buildDiagram_manyToMany_drawsAManyToManyRelation(self):
        diagram = MermaidErDiagramBuilder.build_diagram(
            [QuestionaireTrafficSourceResponse]
        )

        self.assertIn("        ManyToManyField sources\n", diagram)
        self.assertIn(
            '    QuestionaireTrafficSourceResponse }o--o{ QuestionaireTrafficSourceOption : "sources"',
            diagram,
        )
