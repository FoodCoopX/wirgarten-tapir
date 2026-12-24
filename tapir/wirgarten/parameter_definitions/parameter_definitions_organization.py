import typing

from tapir.configuration.models import TapirParameterDatatype
from tapir.configuration.parameter import ParameterMeta, get_parameter_value
from tapir.core.config import (
    LEGAL_STATUS_COOPERATIVE,
    LEGAL_STATUS_OPTIONS,
    THEME_OPTIONS,
    THEME_TEST,
)
from tapir.wirgarten.constants import ParameterCategory
from tapir.wirgarten.is_debug_instance import is_debug_instance
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import legal_status_is_cooperative

if typing.TYPE_CHECKING:
    from tapir.wirgarten.parameters import (
        ParameterDefinitions,
    )


class ParameterDefinitionsOrganization:
    @classmethod
    def define_all_parameters_organization(cls, importer: ParameterDefinitions):
        parameter_order = 100

        importer.parameter_definition(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS,
            label="Rechtsform der Organisation",
            datatype=TapirParameterDatatype.STRING,
            initial_value=LEGAL_STATUS_COOPERATIVE,
            description="",
            category=ParameterCategory.ORGANIZATION,
            order_priority=parameter_order,
            meta=ParameterMeta(options=LEGAL_STATUS_OPTIONS),
            enabled=is_debug_instance(),
        )
        parameter_order -= 1

        importer.parameter_definition(
            key=ParameterKeys.ORGANISATION_THEME,
            label="Theme",
            datatype=TapirParameterDatatype.STRING,
            initial_value=THEME_TEST,
            description="",
            category=ParameterCategory.ORGANIZATION,
            order_priority=parameter_order,
            meta=ParameterMeta(options=THEME_OPTIONS),
        )
        parameter_order -= 1

        importer.parameter_definition(
            key=ParameterKeys.ORGANISATION_QUESTIONAIRE_SOURCES,
            label="Vertriebskanäle",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Social Media, Zeitung, Suchmaschine",
            description="Welche Kanäle zur Auswahl stehen am Ende der BestellWizard, als Komma-getrennte Liste. Beispiel: 'Social Media, Zeitung, Suchmaschine'",
            category=ParameterCategory.ORGANIZATION,
            order_priority=parameter_order,
        )
        parameter_order -= 1

        importer.parameter_definition(
            key=ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES,
            label="Bestellung ohne Genossenschaftsanteile erlauben (Befreiung)",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            description="Wenn aktiviert, erscheint im Bestellformular eine zusätzliche Checkbox. Wer sie ankreuzt, kann Produkte bestellen, ohne Genossenschaftsanteile zu zeichnen, und wird nicht Mitglied der Genossenschaft.",
            category=ParameterCategory.ORGANIZATION,
            order_priority=parameter_order,
            meta=ParameterMeta(show_only_when=legal_status_is_cooperative),
        )
        parameter_order -= 1

        importer.parameter_definition(
            key=ParameterKeys.LABEL_STUDENT_CHECKBOX,
            label="Text der Checkbox für die Bestellung ohne Genossenschaftsanteile",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Ich zeichne keine Genossenschaftsanteile",
            description="Text neben der Checkbox im Bestellformular und bei den persönlichen Daten im Mitgliederbereich",
            category=ParameterCategory.ORGANIZATION,
            order_priority=parameter_order,
            meta=ParameterMeta(
                show_only_when=lambda cache: legal_status_is_cooperative(cache)
                and get_parameter_value(
                    key=ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES,
                    cache=cache,
                )
            ),
        )
        parameter_order -= 1

        importer.parameter_definition(
            key=ParameterKeys.STUDENT_CHECKBOX_EXPLANATION_TEXT,
            label="Erklärungstext zur Bestellung ohne Genossenschaftsanteile im Bestellformular",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Das ist nur in Ausnahmefällen möglich, z. B. als Student:in. Bitte sende einen Nachweis per E-Mail an {{kontakt_mail}}.",
            description="",
            category=ParameterCategory.ORGANIZATION,
            order_priority=parameter_order,
            meta=ParameterMeta(
                show_only_when=lambda cache: legal_status_is_cooperative(cache)
                and get_parameter_value(
                    key=ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES,
                    cache=cache,
                ),
                vars_hint=["kontakt_mail"],
            ),
        )
        parameter_order -= 1

        importer.parameter_definition(
            key=ParameterKeys.BESTELLWIZARD_STEP10_FLAG_STUDENT,
            label="Titel in der Zusammenfassung des Bestellformulars, wenn keine Genossenschaftsanteile gezeichnet werden",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Keine Mitgliedschaft in der Genossenschaft",
            description="",
            category=ParameterCategory.ORGANIZATION,
            order_priority=parameter_order,
            meta=ParameterMeta(
                show_only_when=lambda cache: legal_status_is_cooperative(cache)
                and get_parameter_value(
                    key=ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES,
                    cache=cache,
                )
            ),
        )
        parameter_order -= 1

        importer.parameter_definition(
            key=ParameterKeys.BESTELLWIZARD_STEP10_TEXT_STUDENT,
            label="Text in der Zusammenfassung des Bestellformulars, wenn keine Genossenschaftsanteile gezeichnet werden",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Du zeichnest keine Genossenschaftsanteile.",
            description="",
            category=ParameterCategory.ORGANIZATION,
            order_priority=parameter_order,
            meta=ParameterMeta(
                show_only_when=lambda cache: legal_status_is_cooperative(cache)
                and get_parameter_value(
                    key=ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES,
                    cache=cache,
                )
            ),
        )
        parameter_order -= 1

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_PHONE_NUMBER_REQUIRED,
            label="Telefonnummer ist ein Pflichtfeld",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            description="Wenn aktiviert, muss im BestellWizard, beim Anlegen eines neuen Mitglieds in der Mitgliederliste und beim Bearbeiten der persönlichen Daten eine Telefonnummer angegeben werden. Wenn deaktiviert, ist die Telefonnummer überall optional.",
            category=ParameterCategory.ORGANIZATION,
            order_priority=parameter_order,
        )
        parameter_order -= 1
