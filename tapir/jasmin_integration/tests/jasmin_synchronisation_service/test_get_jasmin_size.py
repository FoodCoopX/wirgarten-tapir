from apps.commissioning.models.choices import ShareTypeVariationSizeOptions

from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
    JasminSynchronisationException,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestGetJasminSize(TapirUnitTest):
    def test_getJasminSize_nameIsASizeValue_returnsThatSize(self):
        self.assertEqual(
            ShareTypeVariationSizeOptions.L,
            JasminSynchronisationService.get_jasmin_size("l"),
        )

    def test_getJasminSize_nameContainsAKeyword_returnsTheKeywordsSize(self):
        self.assertEqual(
            ShareTypeVariationSizeOptions.FULL,
            JasminSynchronisationService.get_jasmin_size("Ganzer Hühneranteil"),
        )

    def test_getJasminSize_nameContainsASizeAsWord_returnsThatSize(self):
        for product_name, expected_size in [
            ("L-Ernteanteil", ShareTypeVariationSizeOptions.L),
            ("XL-Ernteanteil", ShareTypeVariationSizeOptions.XL),
            ("Ernteanteil S", ShareTypeVariationSizeOptions.S),
            ("Ernteanteil_XXL", ShareTypeVariationSizeOptions.XXL),
        ]:
            with self.subTest(product_name=product_name):
                self.assertEqual(
                    expected_size,
                    JasminSynchronisationService.get_jasmin_size(product_name),
                )

    def test_getJasminSize_noSizeOrSeveralSizesInName_raisesException(self):
        for product_name in ["Lieferung", "Ernteanteil s", "S/M-Anteil"]:
            with self.subTest(product_name=product_name):
                with self.assertRaisesMessage(
                    JasminSynchronisationException,
                    f"Folgende Produktgröße wird von Jasmin nicht unterstützt: {product_name}",
                ):
                    JasminSynchronisationService.get_jasmin_size(product_name)
