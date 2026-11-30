from importlib import import_module

from django.apps import apps
from django.db import connection

from tapir.configuration.models import TapirParameter
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

update_payment_title = import_module(
    "tapir.bestell_wizard.migrations.0003_neutral_payment_step_title"
).update_payment_title


class TestUpdatePaymentTitle(TapirIntegrationTest):
    def test_updatePaymentTitle_existingValues_updatesOnlyStockTitle(self):
        key = "wirgarten.bestellwizard.step9.title"
        for value, expected in [
            (
                "Für die Abwicklung der Zahlungen benötigen wir noch deine Bankverbindung.",
                "Zahlung",
            ),
            (
                "Deine Zahlungsvereinbarung, {vorname}",
                "Deine Zahlungsvereinbarung, {vorname}",
            ),
            ("", ""),
        ]:
            with self.subTest(value=value):
                parameter, _ = TapirParameter.objects.update_or_create(
                    key=key,
                    defaults={
                        "value": value,
                        "label": "Payment title",
                        "category": "Wizard",
                        "datatype": "string",
                    },
                )

                update_payment_title(
                    apps=apps, schema_editor=connection.schema_editor()
                )

                parameter.refresh_from_db()
                self.assertEqual(expected, parameter.value)
