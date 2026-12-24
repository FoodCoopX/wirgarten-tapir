import typing

from django.core.validators import MaxValueValidator, MinValueValidator

from tapir.configuration.models import TapirParameterDatatype
from tapir.configuration.parameter import ParameterMeta, get_parameter_value
from tapir.wirgarten.constants import ParameterCategory, OPTIONS_WEEKDAYS
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.validators import validate_html, validate_optional_url

if typing.TYPE_CHECKING:
    from tapir.wirgarten.parameters import (
        ParameterDefinitions,
    )


class ParameterDefinitionsMemberDashboard:
    @classmethod
    def define_all_parameters_member_dashboard(cls, importer: ParameterDefinitions):
        importer.parameter_definition(
            key=ParameterKeys.MEMBER_PICKUP_LOCATION_CHANGE_UNTIL,
            label="Kommissioniervariable",
            datatype=TapirParameterDatatype.INTEGER,
            initial_value=6,
            description="Es gilt der gewählte Tag bis 23:59 Uhr. Tag, bis zu dem eine Abholort-Änderung möglich ist. Danach werden Kommissionier-Listen für die jeweilige Woche erstellt.",
            category=ParameterCategory.MEMBER_DASHBOARD,
            meta=ParameterMeta(options=OPTIONS_WEEKDAYS),
        )

        MEMBER_RENEWAL_ALERT_VARS = [
            "member",
            "contract_end_date",
            "next_period_start_date",
            "next_period_end_date",
        ]

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_RENEWAL_ALERT_UNKOWN_HEADER,
            label="Überschrift: Hinweis zur Vertragsverlängerung -> Mitglied hat weder verlängert noch gekündigt",
            datatype=TapirParameterDatatype.STRING,
            initial_value="{member.first_name}, dein Ernteanteil läuft bald aus!",
            description="Überschrift der Hinweisbox. Dieser Hinweis wird angezeigt, sofern das Mitglied seine Verträge weder verlängert noch explizit gekündigt hat (erscheint 3 Monate vor Beginn der nächsten Vertragsperiode im Mitgliederbereich).",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=801,
            meta=ParameterMeta(
                vars_hint=MEMBER_RENEWAL_ALERT_VARS,
                show_only_when=lambda cache: not get_parameter_value(
                    ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
                ),
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_RENEWAL_ALERT_UNKOWN_CONTENT,
            label="Text: Hinweis zur Vertragsverlängerung -> Mitglied hat weder verlängert noch gekündigt",
            datatype=TapirParameterDatatype.STRING,
            initial_value="""Als <strong>bestehendes Mitglied</strong> hast du <strong>Vorrang</strong> beim Zeichnen von Ernteanteilen und Zusatzabos. Ab sofort kannst du deine Verträge für die <strong>nächste Saison</strong> verlängern.<br/><small>Andernfalls enden deine Verträge automatisch am {contract_end_date}.</small>""",
            description="Inhalt der Hinweisbox (HTML). Dieser Hinweis wird angezeigt, sofern das Mitglied seine Verträge weder verlängert noch explizit gekündigt hat (erscheint 3 Monate vor Beginn der nächsten Vertragsperiode im Mitgliederbereich).",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=800,
            meta=ParameterMeta(
                vars_hint=MEMBER_RENEWAL_ALERT_VARS,
                validators=[
                    validate_html,
                ],
                textarea=True,
                show_only_when=lambda cache: not get_parameter_value(
                    ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
                ),
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_RENEWAL_ALERT_CANCELLED_HEADER,
            label="Überschrift: Hinweis zur Vertragsverlängerung -> Mitglied hat explizit gekündigt",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Schade, dass du gehst, {member.first_name}!",
            description="Überschrift der Hinweisbox. Dieser Hinweis wird angezeigt, wenn das Mitglied seine Verträge explizit zum Ende der Saison gekündigt hat und es noch freie Ernteanteile für die nächste Vertragsperiode gibt (erscheint 3 Monate vor Beginn der nächsten Vertragsperiode im Mitgliederbereich).",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=701,
            meta=ParameterMeta(
                vars_hint=MEMBER_RENEWAL_ALERT_VARS,
                show_only_when=lambda cache: not get_parameter_value(
                    ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
                ),
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_RENEWAL_ALERT_CANCELLED_CONTENT,
            label="Text: Hinweis zur Vertragsverlängerung -> Mitglied hat explizit gekündigt",
            datatype=TapirParameterDatatype.STRING,
            initial_value="""Du wolltest keine neuen Ernteanteile für den Zeitraum <strong>{next_period_start_date} - {next_period_end_date}</strong> zeichnen. Hast du es dir anders überlegt? Dann verlängere jetzt hier deinen Erntevertrag.""",
            description="Inhalt der Hinweisbox (HTML). Dieser Hinweis wird angezeigt, wenn das Mitglied seine Verträge explizit zum Ende der Saison gekündigt hat und es noch freie Ernteanteile für die nächste Vertragsperiode gibt (erscheint 3 Monate vor Beginn der nächsten Vertragsperiode im Mitgliederbereich).",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=700,
            meta=ParameterMeta(
                textarea=True,
                vars_hint=MEMBER_RENEWAL_ALERT_VARS,
                validators=[
                    validate_html,
                ],
                show_only_when=lambda cache: not get_parameter_value(
                    ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
                ),
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_RENEWAL_ALERT_RENEWED_HEADER,
            label="Überschrift: Hinweis zur Vertragsverlängerung -> Mitglied hat Verträge verlängert",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Schön, dass du dabeibleibst, {member.first_name}!",
            description="Überschrift der Hinweisbox. Dieser Hinweis wird angezeigt, wenn das Mitglied seine Verträge für die nächste Saison verlängert hat (erscheint 3 Monate vor Beginn der nächsten Vertragsperiode im Mitgliederbereich).",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=601,
            meta=ParameterMeta(
                vars_hint=MEMBER_RENEWAL_ALERT_VARS,
                show_only_when=lambda cache: not get_parameter_value(
                    ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
                ),
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_RENEWAL_ALERT_RENEWED_CONTENT,
            label="Text: Hinweis zur Vertragsverlängerung -> Mitglied hat Verträge verlängert",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Deine Verträge wurden verlängert vom <strong>{next_period_start_date} - {next_period_end_date}</strong>.",
            description="Inhalt der Hinweisbox (HTML). Dieser Hinweis wird angezeigt, wenn das Mitglied seine Verträge für die nächste Saison verlängert hat (erscheint 3 Monate vor Beginn der nächsten Vertragsperiode im Mitgliederbereich).",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=600,
            meta=ParameterMeta(
                vars_hint=MEMBER_RENEWAL_ALERT_VARS + ["contract_list"],
                validators=[
                    validate_html,
                ],
                textarea=True,
                show_only_when=lambda cache: not get_parameter_value(
                    ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
                ),
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_RENEWAL_ALERT_WAITLIST_HEADER,
            label="Überschrift: Hinweis zur Vertragsverlängerung -> Keine Kapazität (Warteliste)",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Wir haben keine Ernteanteile mehr, {member.first_name}!",
            description="Überschrift der Hinweisbox. Dieser Hinweis wird angezeigt, wenn das Mitglied nicht verlängert hat (auch nach einer Kündigung) und die Kapazität für Ernteanteile in der nächsten Vertragsperiode aufgebraucht ist. Über den Knopf darunter kommt das Mitglied auf die Warteliste (erscheint 3 Monate vor Beginn der nächsten Vertragsperiode im Mitgliederbereich).",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=501,
            meta=ParameterMeta(
                vars_hint=MEMBER_RENEWAL_ALERT_VARS,
                show_only_when=lambda cache: not get_parameter_value(
                    ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
                ),
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_RENEWAL_ALERT_WAITLIST_CONTENT,
            label="Text: Hinweis zur Vertragsverlängerung -> Keine Kapazität (Warteliste)",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Deine Verträge enden am <strong>{contract_end_date}</strong>. Leider gibt es keine freien Ernteanteile mehr für die nächste Anbausaison. Wenn du möchtest, benachrichtigen wir dich, sobald wir wieder freie Ernteanteile haben.",
            description="Inhalt der Hinweisbox (HTML). Dieser Hinweis wird angezeigt, wenn das Mitglied nicht verlängert hat (auch nach einer Kündigung) und die Kapazität für Ernteanteile in der nächsten Vertragsperiode aufgebraucht ist. Über den Knopf darunter kommt das Mitglied auf die Warteliste (erscheint 3 Monate vor Beginn der nächsten Vertragsperiode im Mitgliederbereich).",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=500,
            meta=ParameterMeta(
                vars_hint=MEMBER_RENEWAL_ALERT_VARS,
                validators=[
                    validate_html,
                ],
                textarea=True,
                show_only_when=lambda cache: not get_parameter_value(
                    ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, cache=cache
                ),
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_CANCELLATION_REASON_CHOICES,
            label="Kündigungsgründe",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Menge (zu viel); Menge (zu wenig); Preis; Vielfalt; Qualität; Weg-/Umzug",
            description="Die Kündigungsgründe, die ein Mitglied bei der Kündigung auswählen kann. Die einzelnen Gründe werden durch Semikolon ';' getrennt angegeben.",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=400,
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS,
            label="Mitglieder können deren eigene Zahlungsreihe sehen",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            description="Im Mitgliederbereich gibt es ein Abteil 'Nächste Zahlung' und ein Popup mit der Zahlungsreihe. Wenn dieses Parameter ausgeschaltet ist ist dieses Abteil nur für Admins sichtbar.",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=300,
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBERS_CAN_UPDATE_THEIR_CONTRACTS,
            label="Mitglieder können deren eigene Verträge anpassen",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            description="Im Mitgliederbereich können Mitglieder deren Verträge (z.B. Ernteanteil) und Solidarbeitrag selber anpassen. "
            "Wenn dieses Parameter ausgeschaltet ist, können die Mitglieder selber nichts anpassen. "
            "Admins können weiterhin alle Anpassungen ausführen. "
            "Wenn es eingeschaltet ist, können die Mitglieder deren Verträge selber anpassen, dafür nur 'nach Oben' (Höhere Solidarbeitrag, größere Anteil-Größe...)'",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=200,
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBERS_CAN_CHANGE_PICKUP_LOCATION,
            label="Mitglieder können deren Abholort selber ändern",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            description="Im Mitgliederbereich können Mitglieder deren eigenen Abholort selber ändern. "
            "Wenn dieses Parameter ausgeschaltet ist, können die Mitglieder ihren Abholort nicht mehr selber anpassen. "
            "Den Mitgliedern wird im Mitgliederbereich über einen Hilfstext angezeigt, dass sie sich zur "
            "Abholortänderung an die Verwaltung wenden müssen. "
            "Admins können weiterhin den Abholort für jedes Mitglied ändern.",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=150,
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_DASHBOARD_PICKUP_LOCATION_LABEL,
            label="Bezeichnung für den Abholort im Mitgliederbereich und im Bestellwizard",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Abholort",
            description="Wie der Abholort im Mitgliederbereich und im Bestellwizard genannt wird, z.B. 'Abholort', 'Verteilstation' oder 'Depot'. "
            "Im Mitgliederbereich wird die Bezeichnung in der Kachel 'Abholung' als Spaltenüberschrift in der Tabelle der Abholungen und "
            "im Button zum Ändern des Abholorts verwendet (z.B. 'Abholort ändern'). "
            "Im Bestellwizard erscheint sie überall, wo der Abholort genannt wird (z.B. Fortschrittsanzeige, Warenkorb, Zusammenfassung). "
            "Andere Seiten (z.B. E-Mails, Admin-Bereich) sind davon nicht betroffen.",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=149,
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_DELIVERY_ADDRESS_CHANGE_WARNING_TEXT,
            label="Hinweis bei Änderung der Lieferadresse nach der Kommissionierfrist",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Die Kommissionierlisten für diese Woche sind schon erstellt. Deine Änderung gilt "
            "eventuell erst ab der nächsten Lieferung. Bitte melde dich bei der Verwaltung, wenn die Lieferung "
            "dieser Woche an die neue Adresse gehen soll.",
            description="Wird im Mitgliederbereich beim Ändern der Lieferadresse angezeigt, wenn die "
            "Kommissioniervariable für die nächste Lieferung schon überschritten ist.",
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=148,
            meta=ParameterMeta(textarea=True),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_ENABLED,
            label="Link-Karte anzeigen",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=False,
            description=(
                "Blendet im Mitgliederbereich eine Karte mit einem großen Button ein, der eine weitere Seite "
                "eurer Solawi öffnet, z. B. euer Mitgliederforum, ein Wiki oder eine Seite mit Neuigkeiten. "
                "Sinnvoll, wenn es neben Tapir eine zweite Seite für Infos und Austausch gibt. Die Karte steht "
                "am Computer rechts ganz oben, auf dem Handy weiter unten direkt nach „Hilfe & Infos“. "
                "Nach dem Aktivieren und Speichern erscheinen hier die Felder für Titel, Erklärungstext, "
                "Button-Text, Link und Hilfetext."
            ),
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=1105,
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_TITLE,
            label="Link-Karte: Titel",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Mitgliederforum",
            description=(
                "Überschrift im Kopf der Karte, z. B. „Mitgliederforum“. Nennt die Seite so, wie eure Mitglieder "
                "sie kennen. Nur reiner Text ohne Formatierung. Auf dem Handy passen etwa 25 Zeichen in eine "
                "Zeile, längere Titel brechen um."
            ),
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=1104,
            meta=ParameterMeta(show_only_when=cls.is_link_card_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_TEXT,
            label="Link-Karte: Erklärungstext",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description=(
                "Ein bis drei kurze Sätze, was Mitglieder auf der verlinkten Seite finden, z. B. „Neuigkeiten, "
                "Termine und den Austausch mit anderen Mitgliedern findest du in unserem Forum.“ Hilfreich ist "
                "auch, ob man sich dort mit demselben Login anmeldet. Nur reiner Text: HTML wird nicht "
                "umgesetzt, Zeilenumbrüche bleiben erhalten. Am besten höchstens etwa 250 Zeichen, damit die "
                "Karte übersichtlich bleibt. Leer gelassen zeigt die Karte nur Titel und Button."
            ),
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=1103,
            meta=ParameterMeta(textarea=True, show_only_when=cls.is_link_card_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_BUTTON_TEXT,
            label="Link-Karte: Button-Text",
            datatype=TapirParameterDatatype.STRING,
            initial_value="Zum Forum",
            description=(
                "Beschriftung des großen Buttons, z. B. „Zum Forum“ oder „Zum Wiki“. Kurz und als Aufforderung "
                "formulieren. Ein Symbol neben dem Text zeigt automatisch, dass sich die Seite in einem neuen "
                "Tab öffnet. Auf dem Handy passen etwa 20 Zeichen in eine Zeile."
            ),
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=1102,
            meta=ParameterMeta(show_only_when=cls.is_link_card_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_URL,
            label="Link-Karte: Link",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description=(
                "Vollständige Adresse der Seite, die der Button öffnet, beginnend mit https://, z. B. "
                "https://forum.eure-solawi.de. Die Seite öffnet sich in einem neuen Tab, der Mitgliederbereich "
                "bleibt offen. Solange hier kein Link steht, wird die Karte nicht angezeigt, auch wenn "
                "„Link-Karte anzeigen“ aktiviert ist."
            ),
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=1101,
            meta=ParameterMeta(
                validators=[validate_optional_url],
                show_only_when=cls.is_link_card_enabled,
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_HELP_TEXT,
            label="Link-Karte: Hilfetext",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description=(
                "Optionaler Text für Fragen, die nicht in die Karte selbst passen, z. B. wie man sich das erste "
                "Mal anmeldet, was man bei Login-Problemen tun kann oder wer das Forum betreut. Wenn hier etwas "
                "steht, zeigt die Karte oben rechts einen „?“-Button, der den Text beim Antippen aufklappt, wie "
                "bei den anderen Karten. Nur reiner Text, Zeilenumbrüche bleiben erhalten. Am besten nicht mehr "
                "als etwa 500 Zeichen. Leer gelassen gibt es keinen „?“-Button."
            ),
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=1100,
            meta=ParameterMeta(textarea=True, show_only_when=cls.is_link_card_enabled),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_NUMBER_PREFIX,
            label="Mitgliedsnummer: Präfix",
            datatype=TapirParameterDatatype.STRING,
            initial_value="",
            description=(
                "Präfix, der bei der Anzeige jeder Mitgliedsnummer vorangestellt "
                "wird. In der Datenbank wird nur die reine Zahl gespeichert. "
                "Beispiel: 'BT' ergibt 'BT0017'."
            ),
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=1000,
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_NUMBER_ZERO_PAD_LENGTH,
            label="Mitgliedsnummer: Mindestanzahl Stellen (Zero-Padding)",
            datatype=TapirParameterDatatype.INTEGER,
            initial_value=0,
            description=(
                "Mindestanzahl der Ziffern. Die Zahl wird auf diese Länge links "
                "mit Nullen aufgefüllt. 0 = kein Auffüllen. "
                "Beispiel: Wert=4, Zahl=17 → '0017'; Wert=4, Zahl=123456 → '123456'."
            ),
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=999,
            meta=ParameterMeta(
                validators=[
                    MinValueValidator(limit_value=0),
                    MaxValueValidator(limit_value=20),
                ]
            ),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_NUMBER_START_VALUE,
            label="Mitgliedsnummer: Startwert des Zählers",
            datatype=TapirParameterDatatype.INTEGER,
            initial_value=1,
            description=(
                "Ab welchem Wert der Zähler beginnt. Wirkt als untere Schranke: "
                "Neue Nummern sind mindestens so hoch wie dieser Wert. "
                "Sind bereits höhere Nummern vergeben, wird MAX+1 verwendet."
            ),
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=997,
            meta=ParameterMeta(validators=[MinValueValidator(limit_value=1)]),
        )

        importer.parameter_definition(
            key=ParameterKeys.MEMBER_NUMBER_ONLY_AFTER_TRIAL,
            label="Mitgliedsnummer erst nach Ablauf der Probezeit vergeben",
            datatype=TapirParameterDatatype.BOOLEAN,
            initial_value=True,
            description=(
                "Wenn aktiv, bekommen Mitglieder erst nach Ablauf der Probezeit "
                "eine Mitgliedsnummer. Ansonsten wird die Nummer sofort vergeben."
            ),
            category=ParameterCategory.MEMBER_DASHBOARD,
            order_priority=996,
            meta=ParameterMeta(
                show_only_when=lambda cache: get_parameter_value(
                    ParameterKeys.TRIAL_PERIOD_ENABLED, cache=cache
                ),
            ),
        )

    @staticmethod
    def is_link_card_enabled(cache: dict) -> bool:
        return get_parameter_value(
            ParameterKeys.MEMBER_DASHBOARD_LINK_CARD_ENABLED, cache=cache
        )
