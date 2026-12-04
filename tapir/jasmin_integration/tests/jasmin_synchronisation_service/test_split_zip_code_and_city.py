from tapir.core.services.jasmin_synchronisation_service import (
    JasminSynchronisationService,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestSplitZipCodeAndCity(TapirUnitTest):
    def test_splitZipCodeAndCity_startsWithZipCode_returnsZipCodeAndCity(self):
        self.assertEqual(
            ("21339", "Lüneburg an der Ilmenau"),
            JasminSynchronisationService.split_zip_code_and_city(
                " 21339 Lüneburg an der Ilmenau "
            ),
        )

    def test_splitZipCodeAndCity_noZipCode_returnsOnlyCity(self):
        self.assertEqual(
            ("", "Lüneburg"),
            JasminSynchronisationService.split_zip_code_and_city("Lüneburg"),
        )
