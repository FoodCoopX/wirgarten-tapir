import importlib

from django.apps import apps
from django.test import TestCase

from tapir.configuration.models import TapirParameter, TapirParameterDatatype
from tapir.wirgarten.parameter_keys import ParameterKeys

migration = importlib.import_module(
    "tapir.wirgarten.migrations.0163_shorten_extra_mail_addresses_explanation_text"
)


class TestShortenExtraMailAddressesExplanationTextForward(TestCase):
    def set_text(self, text: str):
        TapirParameter.objects.update_or_create(
            key=ParameterKeys.EXPLANATION_TEXT_EXTRA_MAIL_ADDRESSES,
            defaults={"value": text, "datatype": TapirParameterDatatype.STRING.value},
        )

    def get_text(self) -> str:
        return TapirParameter.objects.get(
            key=ParameterKeys.EXPLANATION_TEXT_EXTRA_MAIL_ADDRESSES
        ).value

    def test_forwards_formerDefault_setsNewDefault(self):
        for former_default in migration.FORMER_DEFAULTS:
            self.set_text(former_default)

            migration.forwards(apps, None)

            self.assertEqual(migration.NEW_DEFAULT, self.get_text())

    def test_forwards_formerDefaultWithOtherWhitespace_setsNewDefault(self):
        self.set_text(" ".join(migration.FORMER_DEFAULTS[-1].split()))

        migration.forwards(apps, None)

        self.assertEqual(migration.NEW_DEFAULT, self.get_text())

    def test_forwards_customText_keepsText(self):
        self.set_text("<p>Eigener Text</p>")

        migration.forwards(apps, None)

        self.assertEqual("<p>Eigener Text</p>", self.get_text())
