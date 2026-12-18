from django.test import SimpleTestCase

from tapir.associations.models import AssociationMembershipCreatedLogEntry
from tapir.payments.models import MemberCreditCreatedLogEntry
from tapir.utils.models import MemberImportedLogEntry


class TestRender(SimpleTestCase):
    """ModelLogEntry passes its ``values`` dict to the detail templates, which iterate it.

    The dict must not be iterated directly (that yields the keys, breaking the unpacking loop);
    the templates use ``values.items``. These tests render every template that runs such a loop.
    """

    def test_render_memberCreditCreatedLogEntry_valuesProvided_rendersAmountAndComment(
        self,
    ):
        log_entry = MemberCreditCreatedLogEntry(
            values={"amount": "12.70", "comment": "Test-Grund"}
        )

        rendered = log_entry.render()

        self.assertIn("Wert: 12,70 \u20ac", rendered)
        self.assertIn("Grund: Test-Grund", rendered)

    def test_render_memberImportedLogEntry_valuesProvided_rendersAllPairs(self):
        log_entry = MemberImportedLogEntry(values={"number": "123", "name": "Erika"})

        rendered = log_entry.render()

        self.assertIn("number: 123", rendered)
        self.assertIn("name: Erika", rendered)

    def test_render_associationMembershipCreatedLogEntry_valuesProvided_rendersDates(
        self,
    ):
        log_entry = AssociationMembershipCreatedLogEntry(
            values={"start_date": "2026-01-01", "end_date": "2026-12-31"}
        )

        rendered = log_entry.render()

        self.assertIn("Start-Datum: 01.01.2026", rendered)
        self.assertIn("End-Datum: 31.12.2026", rendered)
