import importlib

from django.apps import apps
from django.test import TestCase

from tapir.configuration.models import TapirParameter, TapirParameterDatatype
from tapir.wirgarten.parameters import ParameterDefinitions

migration = importlib.import_module(
    "tapir.wirgarten.migrations.0169_replace_untouched_default_texts"
)


class TestReplaceUntouchedDefaultTextsForward(TestCase):
    def set_text(self, key: str, text: str):
        TapirParameter.objects.update_or_create(
            key=key,
            defaults={"value": text, "datatype": TapirParameterDatatype.STRING.value},
        )

    def get_text(self, key: str) -> str:
        return TapirParameter.objects.get(key=key).value

    def test_forwards_formerDefaults_setsNewDefaults(self):
        for key, former_default, _ in migration.CHANGED_DEFAULTS:
            self.set_text(key, former_default)

        migration.forwards(apps, None)

        for key, _, new_default in migration.CHANGED_DEFAULTS:
            self.assertEqual(new_default, self.get_text(key))

    def test_forwards_customTexts_keepsTexts(self):
        for key, _, _ in migration.CHANGED_DEFAULTS:
            self.set_text(key, "Eigener Text")

        migration.forwards(apps, None)

        for key, _, _ in migration.CHANGED_DEFAULTS:
            self.assertEqual("Eigener Text", self.get_text(key))

    def test_forwards_parametersDontExist_doesNothing(self):
        TapirParameter.objects.all().delete()

        migration.forwards(apps, None)

        self.assertFalse(TapirParameter.objects.exists())

    def test_importDefinitions_default_createsTheSameTextsAsTheMigration(self):
        ParameterDefinitions().import_definitions(bulk_create=True)

        for key, _, new_default in migration.CHANGED_DEFAULTS:
            self.assertEqual(new_default, self.get_text(key))
