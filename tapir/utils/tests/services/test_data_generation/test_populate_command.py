from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from tapir.utils.config import Organization
from tapir.utils.services.test_data_generation.data_generator import DataGenerator
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(DataGenerator, "generate_all", autospec=True)
@patch.object(DataGenerator, "clear", autospec=True)
class TestPopulateCommand(TapirIntegrationTest):
    def test_resetAll_noOrganization_defaultsToBiotop(self, _clear, mock_generate_all):
        call_command("populate", "--reset_all")

        self.assertEqual(mock_generate_all.call_args.args[0], Organization.BIOTOP)

    def test_resetAll_positionalOrganization_isUsed(self, _clear, mock_generate_all):
        call_command("populate", "--reset_all", "WIRGARTEN")

        self.assertEqual(mock_generate_all.call_args.args[0], Organization.WIRGARTEN)

    def test_resetAll_surveyOrganization_isUsed(self, _clear, mock_generate_all):
        call_command("populate", "--reset_all", "SUPERSCHMELZ")

        self.assertEqual(mock_generate_all.call_args.args[0], Organization.SUPERSCHMELZ)

    def test_resetAll_orgOptionIsCaseInsensitive(self, _clear, mock_generate_all):
        call_command("populate", "--reset_all", "--org", "wirgarten")

        self.assertEqual(mock_generate_all.call_args.args[0], Organization.WIRGARTEN)

    def test_resetAll_unknownOrganization_raisesCommandErrorListingTheValidOnes(
        self, _clear, _generate_all
    ):
        with self.assertRaisesMessage(CommandError, "BIOTOP"):
            call_command("populate", "--reset_all", "--org", "nope")

    def test_resetAll_withoutBakeryOrg_doesNotGenerateBakeryData(
        self, _clear, mock_generate_all
    ):
        call_command("populate", "--reset_all")

        self.assertNotEqual(mock_generate_all.call_args.args[0], Organization.BAKERY)

    @override_settings(BAKERY_ENABLED=True)
    def test_resetAll_orgBakery_generatesBakeryData(self, _clear, mock_generate_all):
        call_command("populate", "--reset_all", "--org", "bakery")

        self.assertEqual(mock_generate_all.call_args.args[0], Organization.BAKERY)

    @override_settings(BAKERY_ENABLED=False)
    def test_resetAll_orgBakeryWhileBakeryDisabled_raisesBeforeClearing(
        self, mock_clear, mock_generate_all
    ):
        with self.assertRaises(CommandError):
            call_command("populate", "--reset_all", "--org", "bakery")

        mock_clear.assert_not_called()
        mock_generate_all.assert_not_called()

    def test_clear_doesNotGenerateAnything(self, mock_clear, mock_generate_all):
        call_command("populate", "--clear")

        mock_clear.assert_called_once()
        mock_generate_all.assert_not_called()
