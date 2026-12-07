import typing

from tapir.configuration.models import TapirParameterDatatype
from tapir.configuration.parameter import ParameterMeta, get_parameter_value
from tapir.wirgarten.constants import ParameterCategory, HTML_ALLOWED_TEXT
from tapir.wirgarten.parameter_keys import ParameterKeys

if typing.TYPE_CHECKING:
    from tapir.wirgarten.parameters import (
        ParameterDefinitions,
    )


class ParameterDefinitionsEmails:
    @classmethod
    def define_all_parameters_emails(cls, importer: ParameterDefinitions):
        order_priority = 100

        importer.parameter_definition(
            key=ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES,
            label="Zusätzlich E-Mail-Adressen erlauben",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description="Ob Mitglieder zusätzliche E-Mail-Adressen eintragen können. "
            "Mit persönlichen Mails erhält eine Adresse eine Kopie aller Mails an die Hauptadresse "
            "und übernimmt bei der Bestätigung die Kategorie- und Listenanmeldungen des Mitglieds. "
            "Ohne erhält sie nur Mails der Kategorien und Listen, für die sie angemeldet ist. "
            "Ausschalten stoppt nur die Mails von Tapir an diese Adressen und deren Verwaltung. "
            "Adressen, Anmeldungen und Listen-Abos bleiben erhalten, bis ein Admin sie entfernt.",
            category=ParameterCategory.MAIL,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.EXPLANATION_TEXT_EXTRA_MAIL_ADDRESSES,
            label="Erklärungstext zu zusätzliche Adressen",
            datatype=TapirParameterDatatype.STRING,
            initial_value="""<p>
        Du kannst hier weitere E-Mail-Adressen eintragen. An die neue Adresse schicken wir einen Bestätigungslink. Erst nach der Bestätigung bekommt sie Mails.
</p>""",
            description="Erklärungstext im Modal zu Zusätzliche Adressen im Mitgliederbereich. "
            + HTML_ALLOWED_TEXT,
            category=ParameterCategory.MAIL,
            order_priority=order_priority,
            meta=ParameterMeta(
                textarea=True,
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES, cache=cache
                ),
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.EXTRA_MAIL_ADDRESSES_RECEIVE_DIRECT_MAILS_BY_DEFAULT,
            label="Zusätzliche Adressen: „Erhält auch persönliche Mails“ vorausgewählt",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            description="Ob beim Hinzufügen einer zusätzlichen Adresse der Haken „Erhält auch persönliche Mails“ schon gesetzt ist. "
            "Das Mitglied kann ihn vor dem Hinzufügen trotzdem setzen oder entfernen. "
            "Der Haken erscheint nur, wenn es Mail-Kategorien oder Mailinglisten gibt; sonst erhält eine zusätzliche Adresse immer persönliche Mails.",
            category=ParameterCategory.MAIL,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES, cache=cache
                ),
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.ENABLE_BCC_FOR_MAIL_MODULE,
            label="BCC-Kopien von Mails aus Tapir erhalten",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description="Wenn aktiviert, können weitere E-Mail-Adressen eingetragen werden, die eine Kopie von allen aus Tapir versendeten transaktionalen Mails und/oder Massenmails erhalten. So könnt ihr u.a. den Versand und genauen Inhalt der Mails prüfen.",
            category=ParameterCategory.MAIL,
            order_priority=order_priority,
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.BCC_MAIL_MODULE_TRANSACTIONAL_MAILS,
            label="E-Mail-Adresse als BCC für alle transaktionale Mails",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Diese Adresse erhält eine Kopie aller versendeten transaktionalen Mails. Hier wird auch der Tokenwert mit ausgegeben. Ihr erhaltet die Mail also so, wie das Mitglied.",
            category=ParameterCategory.MAIL,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    key=ParameterKeys.ENABLE_BCC_FOR_MAIL_MODULE, cache=cache
                )
            ),
        )
        order_priority -= 1

        importer.parameter_definition(
            key=ParameterKeys.BCC_MAIL_MODULE_MASS_MAILS,
            label="E-Mail-Adresse als BCC für alle Massenmails",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description="Diese Adresse erhält eine Kopie aller versendeten Massenmails. Wenn das Feld leer bleibt, dann wird keine Kopie an euch versendet (empfohlen).",
            category=ParameterCategory.MAIL,
            order_priority=order_priority,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    key=ParameterKeys.ENABLE_BCC_FOR_MAIL_MODULE, cache=cache
                )
            ),
        )
        order_priority -= 1
