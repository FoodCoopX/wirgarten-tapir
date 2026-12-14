import typing

from django.core.validators import EmailValidator, URLValidator

from tapir.configuration.models import TapirParameterDatatype
from tapir.configuration.parameter import ParameterMeta
from tapir.wirgarten.constants import ParameterCategory
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.validators import validate_optional_url

if typing.TYPE_CHECKING:
    from tapir.wirgarten.parameters import (
        ParameterDefinitions,
    )


class ParameterDefinitionsSite:
    @classmethod
    def define_all_parameters_site(cls, importer: ParameterDefinitions):
        importer.parameter_definition(
            key=ParameterKeys.SITE_NAME,
            label="Standort Name",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Standort Name",
            description="Der Name des Standorts. Beispiel: 'WirGarten Lüneburg eG'",
            category=ParameterCategory.SITE,
            order_priority=1000,
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_STREET,
            label="Straße u. Hausnummer",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Vögelser Str. 25",
            description="Die Straße und Hausnummer des Standorts. Beispiel: 'Vögelser Str. 25'",
            category=ParameterCategory.SITE,
            order_priority=900,
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_POSTCODE,
            label="Postleitzahl",
            datatype=TapirParameterDatatype.STRING,
            initial_value="12345",
            description="Die Postleitzahl des Standorts. Beispiel: '21339'",
            category=ParameterCategory.SITE,
            order_priority=850,
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_CITY,
            label="Ort",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Stadtville",
            description="Der Ort des Standorts. Beispiel: 'Lüneburg'",
            category=ParameterCategory.SITE,
            order_priority=800,
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_EMAIL,
            label="Kontakt Email-Adresse",
            datatype=TapirParameterDatatype.STRING,
            initial_value="contact@example.com",
            description="An diese Adresse sollen sich Mitglieder und Interessierte bei Fragen wenden. Sie erscheint im Mitgliederbereich in allen Hinweisen und im Bestellformular. Sie wird auch in der Kontaktkarte oben rechts im Mitgliederbereich für das Mitglied angezeigt.",
            category=ParameterCategory.SITE,
            meta=ParameterMeta(validators=[EmailValidator()]),
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_ADMIN_EMAIL,
            label="Admin Email",
            datatype=TapirParameterDatatype.STRING,
            initial_value="admin@example.com",
            description="Die Admin Email-Adresse des Standorts. Beispiel: 'tapiradmin@wirgarten.com'",
            category=ParameterCategory.SITE,
            meta=ParameterMeta(validators=[EmailValidator()]),
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_ADMIN_NAME,
            label="Admin/Ansprechpartner Name",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Max Mustermann",
            description="Der Name des Ansprechpartners für Mitglieder",
            category=ParameterCategory.SITE,
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_ADMIN_TELEPHONE,
            label="Admin/Ansprechpartner Telefonnummer",
            datatype=TapirParameterDatatype.STRING,
            initial_value="+49 176 34 45 81 48",
            description="Die Kontakttelefonnummer für Mitglieder. Wenn das Feld leer bleibt, wird im Mitgliederbereich keine Telefonnummer angezeigt.",
            category=ParameterCategory.SITE,
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_ADMIN_IMAGE,
            label="Admin/Ansprechpartner Foto",
            datatype=TapirParameterDatatype.STRING,
            initial_value="/static/wirgarten/images/site_admin_image_placeholder.svg",
            description="Ein Foto der Kontaktperson für Mitglieder",
            category=ParameterCategory.SITE,
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_PRIVACY_LINK,
            label="Link zur Datenschutzerklärung",
            datatype=TapirParameterDatatype.STRING,
            initial_value="https://betrieb.de/datenschutzerklaerung",
            description="Der Link zur Datenschutzerklärung. Beispiel: 'https://lueneburg.wirgarten.com/datenschutzerklaerung'",
            category=ParameterCategory.SITE,
            meta=ParameterMeta(validators=[URLValidator()]),
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_FAQ_LINK,
            label="Link zur Anleitung für den Mitgliederbereich",
            datatype=TapirParameterDatatype.STRING,
            initial_value="https://betrieb.de/faq",
            description="Link zu einer Anleitung, die Mitgliedern erklärt, wie sie den Mitgliederbereich nutzen "
            "(z. B. das Mitglieder-FAQ zum Start von Tapir). "
            "Wird im Mitgliederbereich in der Karte „Hilfe & Infos“ als „Anleitung zum Mitgliederbereich“ angezeigt. "
            "Wenn das Feld leer bleibt, wird der Eintrag nicht angezeigt.",
            category=ParameterCategory.SITE,
            meta=ParameterMeta(validators=[validate_optional_url]),
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_GENERAL_FAQ_LINK,
            label="Link zum allgemeinen FAQ",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Link zu euren häufigen Fragen auf der Website, z. B. wie Ernteanteile, Abholung und Mitgliedschaft funktionieren. "
            "Wird im Mitgliederbereich in der Karte „Hilfe & Infos“ als „Allgemeines FAQ“ angezeigt. "
            "Wenn das Feld leer bleibt, wird der Eintrag nicht angezeigt.",
            category=ParameterCategory.SITE,
            meta=ParameterMeta(validators=[validate_optional_url]),
        )

        importer.parameter_definition(
            key=ParameterKeys.SITE_WEBSITE_LINK,
            label="Link zur Website",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Der Link zur eigenen Website. Beispiel: 'https://lueneburg.wirgarten.com'. "
            "Wird auf der letzten Seite des BestellWizards (nach einer Bestellung oder einer Eintragung auf die Warteliste) "
            "als Button angezeigt, der zurück zur Website führt. Die Beschriftung des Buttons ist in der Kategorie BestellWizard einstellbar. "
            "Wenn das Feld leer bleibt, wird kein Button angezeigt.",
            category=ParameterCategory.SITE,
            meta=ParameterMeta(validators=[validate_optional_url]),
        )
